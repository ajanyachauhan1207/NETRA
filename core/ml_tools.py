"""ML tools: profile data, train and compare models, explain."""

import json

from core.tools import WORKSPACE, _safe

MODEL_PATH = WORKSPACE / "models" / "best_model.joblib"


def _pd():
    import pandas as pd

    return pd


def _load(path: str):
    return _pd().read_csv(_safe(path))


def _preprocessor(X):
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    num = X.select_dtypes(include="number").columns.tolist()
    cat = [c for c in X.columns if c not in num]
    num_pipe = Pipeline(
        [("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]
    )
    cat_pipe = Pipeline(
        [
            ("imp", SimpleImputer(strategy="most_frequent")),
            ("oh", OneHotEncoder(handle_unknown="ignore")),
        ]
    )
    return ColumnTransformer([("num", num_pipe, num), ("cat", cat_pipe, cat)])


def _is_classification(y) -> bool:
    pd = _pd()
    return (not pd.api.types.is_numeric_dtype(y)) or y.nunique() <= 10


def _split(path: str, target: str):
    from sklearn.model_selection import train_test_split

    df = _load(path).dropna(subset=[target])
    X, y = df.drop(columns=[target]), df[target]
    strat = None
    if _is_classification(y) and y.value_counts().min() >= 2:
        strat = y
    return train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=strat
    )


def profile_dataset(path: str) -> str:
    """Profile a CSV in workspace: shape, types, missing, duplicates,
    value counts for low-cardinality columns, numeric stats."""
    df = _load(path)
    missing = df.isna().sum()
    info = {
        "shape": list(df.shape),
        "columns": {c: str(t) for c, t in df.dtypes.items()},
        "missing": missing[missing > 0].to_dict(),
        "duplicates": int(df.duplicated().sum()),
        "value_counts": {
            c: {str(k): int(v) for k, v in df[c].value_counts().items()}
            for c in df.columns
            if df[c].nunique() <= 10
        },
        "numeric_summary": df.describe().round(3).to_dict(),
    }
    return json.dumps(info, default=str)[:5000]


def train_and_compare(path: str, target: str) -> str:
    """Detect task type, run 5-fold CV on several models, save the best,
    report holdout score. target is the column to predict."""
    import joblib
    import numpy as np
    from sklearn.ensemble import (
        GradientBoostingClassifier,
        GradientBoostingRegressor,
        RandomForestClassifier,
        RandomForestRegressor,
    )
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.metrics import (
        accuracy_score,
        f1_score,
        mean_absolute_error,
        r2_score,
        roc_auc_score,
        root_mean_squared_error,
    )
    from sklearn.model_selection import cross_val_score
    from sklearn.pipeline import Pipeline
    from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

    X_tr, X_te, y_tr, y_te = _split(path, target)
    clf = _is_classification(y_tr)
    if clf:
        models = {
            "logistic_regression": LogisticRegression(max_iter=1000),
            "decision_tree": DecisionTreeClassifier(random_state=42),
            "random_forest": RandomForestClassifier(random_state=42),
            "gradient_boosting": GradientBoostingClassifier(random_state=42),
        }
        scoring = "f1_weighted"
    else:
        models = {
            "ridge": Ridge(),
            "decision_tree": DecisionTreeRegressor(random_state=42),
            "random_forest": RandomForestRegressor(random_state=42),
            "gradient_boosting": GradientBoostingRegressor(random_state=42),
        }
        scoring = "r2"

    results, best_name, best_cv = {}, None, -np.inf
    for name, model in models.items():
        pipe = Pipeline([("pre", _preprocessor(X_tr)), ("model", model)])
        try:
            scores = cross_val_score(pipe, X_tr, y_tr, cv=5, scoring=scoring)
        except Exception as e:
            results[name] = f"error: {e}"
            continue
        results[name] = {
            "cv_mean": round(float(scores.mean()), 4),
            "cv_std": round(float(scores.std()), 4),
        }
        if scores.mean() > best_cv:
            best_name, best_cv = name, float(scores.mean())

    if best_name is None:
        return json.dumps({"error": "all models failed", "results": results})

    best = Pipeline(
        [("pre", _preprocessor(X_tr)), ("model", models[best_name])]
    )
    best.fit(X_tr, y_tr)
    pred = best.predict(X_te)
    if clf:
        holdout = {
            "f1_weighted": round(
                float(f1_score(y_te, pred, average="weighted")), 4
            ),
            "accuracy": round(float(accuracy_score(y_te, pred)), 4),
        }
        if y_te.nunique() == 2 and hasattr(best, "predict_proba"):
            try:
                proba = best.predict_proba(X_te)[:, 1]
                holdout["roc_auc"] = round(float(roc_auc_score(y_te, proba)), 4)
            except Exception:
                pass
    else:
        holdout = {
            "r2": round(float(r2_score(y_te, pred)), 4),
            "mae": round(float(mean_absolute_error(y_te, pred)), 4),
            "rmse": round(float(root_mean_squared_error(y_te, pred)), 4),
        }

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(best, MODEL_PATH)
    return json.dumps(
        {
            "task": "classification" if clf else "regression",
            "metric_cv": scoring,
            "results": results,
            "best_model": best_name,
            "validation": {"cv_folds": 5, "holdout_fraction": 0.2, "random_state": 42, "n_train": int(len(X_tr)), "n_test": int(len(X_te))},
            "holdout": holdout,
            "saved_to": "models/best_model.joblib",
        }
    )


def explain_model(path: str, target: str) -> str:
    """Permutation importance of the saved best model on holdout data.
    Run train_and_compare first."""
    import joblib
    from sklearn.inspection import permutation_importance

    if not MODEL_PATH.exists():
        return "No saved model. Run train_and_compare first."
    _, X_te, _, y_te = _split(path, target)
    model = joblib.load(MODEL_PATH)
    res = permutation_importance(
        model, X_te, y_te, n_repeats=5, random_state=42
    )
    ranked = sorted(
        zip(X_te.columns, res.importances_mean), key=lambda t: -t[1]
    )[:10]
    return json.dumps({c: round(float(v), 4) for c, v in ranked})