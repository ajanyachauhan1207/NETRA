"""Data analysis tools: inspect schemas, quality, outliers, clean datasets."""

import json
from pathlib import Path

from core.tools import _safe


def _pd():
    import pandas as pd

    return pd


def _load_csv(path: str):
    return _pd().read_csv(_safe(path))


def inspect_dataset(path: str) -> str:
    """Inspect a CSV in workspace: schema, types, missing values, duplicates,
    IQR outlier counts for numeric columns, and suspicious columns."""
    df = _load_csv(path)
    pd = _pd()
    n_rows = len(df)
    missing = df.isna().sum()

    outliers: dict[str, int] = {}
    for col in df.select_dtypes(include="number").columns:
        s = df[col].dropna()
        if len(s) < 4:
            continue
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        if iqr > 0:
            cnt = int(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).sum())
            if cnt > 0:
                outliers[col] = cnt

    suspicious: list[dict[str, str]] = []
    for col in df.columns:
        nunique = int(df[col].nunique(dropna=True))
        miss_pct = float(missing[col] / n_rows) if n_rows else 0.0
        if nunique <= 1:
            suspicious.append({"column": col, "reason": "constant or all-missing"})
        elif miss_pct > 0.5:
            suspicious.append(
                {"column": col, "reason": f"{miss_pct:.0%} missing values"}
            )
        elif n_rows >= 20 and nunique == n_rows and not pd.api.types.is_float_dtype(df[col]):
            suspicious.append({"column": col, "reason": "unique per row (possible ID)"})

    info = {
        "shape": [int(df.shape[0]), int(df.shape[1])],
        "columns": {c: str(t) for c, t in df.dtypes.items()},
        "missing": {k: int(v) for k, v in missing[missing > 0].items()},
        "duplicates": int(df.duplicated().sum()),
        "outliers_iqr": outliers,
        "suspicious_columns": suspicious,
        "numeric_summary": df.describe().round(3).to_dict(),
    }
    return json.dumps(info, default=str)[:6000]


def clean_dataset(
    path: str,
    output_path: str = "",
    drop_duplicates: bool = True,
    fill_missing: bool = True,
) -> str:
    """Clean a CSV in workspace (drop duplicates, impute missing values) and
    save the cleaned CSV. Returns a transformation log."""
    src = _safe(path)
    pd = _pd()
    df = pd.read_csv(src)
    log: list[str] = [f"Loaded {src.name}: {len(df)} rows, {df.shape[1]} cols"]

    if drop_duplicates:
        dups = int(df.duplicated().sum())
        if dups:
            df = df.drop_duplicates()
            log.append(f"Dropped {dups} duplicate rows")

    if fill_missing:
        for col in df.columns:
            miss = int(df[col].isna().sum())
            if miss == 0:
                continue
            if pd.api.types.is_numeric_dtype(df[col]):
                val = df[col].median()
                df[col] = df[col].fillna(val)
                log.append(f"Filled {miss} missing in '{col}' with median ({val})")
            else:
                mode = df[col].mode(dropna=True)
                val = mode.iloc[0] if len(mode) else "unknown"
                df[col] = df[col].fillna(val)
                log.append(f"Filled {miss} missing in '{col}' with '{val}'")

    if output_path:
        dest = _safe(output_path)
    else:
        p = Path(path)
        dest = _safe(str(p.with_name(f"{p.stem}_cleaned{p.suffix}")))
    dest.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dest, index=False)
    log.append(f"Saved cleaned dataset to {dest.name}: {len(df)} rows")
    return json.dumps({"output_file": dest.name, "rows": len(df), "log": log})


def analyze_correlations(path: str, target: str = "") -> str:
    """Compute numeric feature correlations and suggest candidate modeling tasks."""
    df = _load_csv(path)
    pd = _pd()
    num_df = df.select_dtypes(include="number")
    result: dict = {"numeric_columns": list(num_df.columns)}

    if target and target in df.columns:
        is_clf = (not pd.api.types.is_numeric_dtype(df[target])) or df[target].nunique() <= 10
        result["target"] = target
        result["suggested_task"] = "classification" if is_clf else "regression"
        if target in num_df.columns and len(num_df.columns) > 1:
            corr = num_df.corr(numeric_only=True)[target].drop(target).dropna()
            top = corr.reindex(corr.abs().sort_values(ascending=False).index)
            result["target_correlations"] = {k: round(float(v), 4) for k, v in top.head(10).items()}
    elif len(num_df.columns) > 1:
        corr_mat = num_df.corr(numeric_only=True)
        pairs = []
        cols = list(corr_mat.columns)
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                val = float(corr_mat.iloc[i, j])
                if pd.notna(val):
                    pairs.append((abs(val), cols[i], cols[j], round(val, 4)))
        pairs.sort(reverse=True)
        result["top_pairs"] = [
            {"col1": c1, "col2": c2, "corr": v} for _, c1, c2, v in pairs[:10]
        ]

    candidates = [
        {
            "column": c,
            "task": "classification"
            if (not pd.api.types.is_numeric_dtype(df[c])) or df[c].nunique() <= 10
            else "regression",
            "nunique": int(df[c].nunique()),
        }
        for c in df.columns
        if 2 <= df[c].nunique() <= len(df)
    ]
    result["candidate_targets"] = candidates[:8]
    return json.dumps(result, default=str)[:5000]


def pivot_summary(
    path: str, group_by: str, value_col: str, agg: str = "mean"
) -> str:
    """Group a CSV by group_by and aggregate value_col (mean, sum, count, median, min, max)."""
    df = _load_csv(path)
    if group_by not in df.columns or value_col not in df.columns:
        return f"Error: column not found in {path}"
    allowed = {"mean", "sum", "count", "median", "min", "max"}
    if agg not in allowed:
        return f"Error: agg must be one of {sorted(allowed)}"
    grouped = df.groupby(group_by, dropna=False)[value_col].agg(agg).round(4)
    out = {str(k): float(v) for k, v in grouped.head(30).items()}
    return json.dumps(
        {"group_by": group_by, "value_col": value_col, "agg": agg, "groups": out}
    )


def engineer_features(
    path: str,
    ratio_pairs: str = "",
    log_cols: str = "",
    output_path: str = "",
) -> str:
    """Create derived features on a CSV in workspace/:
    ratio_pairs: comma-separated 'num/den' specs (e.g. 'a/b,c/d')
    log_cols: comma-separated numeric column names for log1p transform."""
    src = _safe(path)
    pd = _pd()
    import numpy as np

    df = pd.read_csv(src)
    created: list[str] = []

    for spec in [s.strip() for s in ratio_pairs.split(",") if "/" in s]:
        num_c, den_c = [x.strip() for x in spec.split("/", 1)]
        if num_c in df.columns and den_c in df.columns:
            col_name = f"{num_c}_per_{den_c}"
            den = df[den_c].replace(0, np.nan)
            df[col_name] = (df[num_c] / den).round(6)
            created.append(col_name)

    for col in [c.strip() for c in log_cols.split(",") if c.strip()]:
        if col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
            col_name = f"log1p_{col}"
            df[col_name] = np.log1p(df[col].clip(lower=0)).round(6)
            created.append(col_name)

    if not created:
        return "Error: no valid features specified or columns not found"

    dest = _safe(output_path) if output_path else _safe(
        str(Path(path).with_name(f"{Path(path).stem}_features{Path(path).suffix}"))
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dest, index=False)
    return json.dumps(
        {"output_file": dest.name, "created_features": created, "shape": list(df.shape)}
    )


def generate_chart(
    path: str,
    x_col: str,
    y_col: str = "",
    kind: str = "hist",
    output_path: str = "chart.png",
) -> str:
    """Generate a PNG chart (hist, bar, scatter, line) from a CSV in workspace/."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    df = _load_csv(path)
    if x_col not in df.columns:
        return f"Error: column '{x_col}' not found"
    if y_col and y_col not in df.columns:
        return f"Error: column '{y_col}' not found"

    fig, ax = plt.subplots(figsize=(7, 4.5))
    try:
        if kind == "hist":
            df[x_col].dropna().plot(kind="hist", ax=ax, title=f"Distribution of {x_col}")
        elif kind == "bar":
            counts = df[x_col].value_counts().head(15)
            counts.plot(kind="bar", ax=ax, title=f"Counts of {x_col}")
        elif kind == "scatter" and y_col:
            df.plot(kind="scatter", x=x_col, y=y_col, ax=ax, title=f"{y_col} vs {x_col}")
        elif kind == "line" and y_col:
            df.plot(kind="line", x=x_col, y=y_col, ax=ax, title=f"{y_col} over {x_col}")
        else:
            return "Error: invalid kind (use hist, bar, scatter, or line with y_col)"
        plt.tight_layout()
        dest = _safe(output_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(dest, dpi=120)
    finally:
        plt.close(fig)
    return json.dumps({"output_file": output_path, "kind": kind})
