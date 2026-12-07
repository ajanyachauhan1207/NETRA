"""9th Model — NETRA Neural Orchestrator (TF-IDF + 3-head MLPClassifier).

Head 1: Single-agent intent router (7 execution agents) with 5-fold CV.
Head 2: Multi-step workflow pipeline predictor (ordered 1-4 agent steps).
Head 3: Risk predictor (read-only vs. side-effect / approval-recommended).
"""

from collections import OrderedDict
import json
from pathlib import Path
import threading
import time

from core.telemetry import record_cache, record_latency

BRAIN_PATH = Path("memory") / "router_brain.joblib"
LOG_PATH = Path("logs") / "runs.jsonl"
CANONICAL_ORDER: tuple[str, ...] = (
    "research",
    "vision",
    "data",
    "ml",
    "code",
    "security",
    "deploy",
)
_VALID_AGENTS = set(CANONICAL_ORDER)
_SENSITIVE_AGENTS = {"code", "deploy"}
_CACHE = None
_LOCK = threading.Lock()
_DECISION_CACHE: OrderedDict[str, tuple[float, dict]] = OrderedDict()
_DECISION_TTL = 180.0
_DECISION_MAX = 256
HIGH_CONFIDENCE = 0.70
MEDIUM_CONFIDENCE = 0.45

SEED_SAMPLES: list[tuple[str, str]] = [
    # research
    ("what is retrieval augmented generation and how does it work", "research"),
    ("compare LangGraph and AutoGen multi-agent frameworks", "research"),
    ("summarize recent papers on LLM reasoning", "research"),
    ("find documentation on FastAPI background tasks", "research"),
    ("explain the difference between precision and recall", "research"),
    ("look up best practices for vector database indexing", "research"),
    ("who invented the transformer architecture and why", "research"),
    ("gather sources on prompt injection defenses", "research"),
    ("what are the pros and cons of microservices vs monolith", "research"),
    ("find recent benchmarks comparing open weight language models", "research"),
    ("explain how gradient boosting works in simple terms", "research"),
    ("search the web for SQLAlchemy async session best practices", "research"),
    # code
    ("write a python function to merge two sorted lists with tests", "code"),
    ("debug the failing unit test in fibonacci.py", "code"),
    ("refactor string_utils.py to remove duplicate logic", "code"),
    ("implement a binary search script in python and run it", "code"),
    ("fix the KeyError bug in the parser module", "code"),
    ("add type hints and docstrings to load_data.py", "code"),
    ("write pytest cases for the authentication helper", "code"),
    ("create a python CLI script that formats JSON files", "code"),
    ("write a recursive python function and verify with unit tests", "code"),
    ("fix the syntax error and failing import in utils.py", "code"),
    ("implement rate limiting middleware in python", "code"),
    ("debug why the python script throws ZeroDivisionError", "code"),
    # data
    ("inspect customer_churn.csv for missing values and duplicates", "data"),
    ("profile the dataset schema, column types, and outliers", "data"),
    ("clean data.csv by imputing missing ages and dropping duplicates", "data"),
    ("run exploratory data analysis and check feature correlations", "data"),
    ("detect suspicious columns or constant fields in sales.csv", "data"),
    ("summarize numeric distributions in the uploaded CSV", "data"),
    ("find data quality issues before modeling", "data"),
    ("compute correlation matrix against the churn column", "data"),
    ("check transactions.csv for null values, data types, and anomalies", "data"),
    ("remove duplicate rows from users.csv and log transformations", "data"),
    ("inspect column cardinality and IQR outliers in housing.csv", "data"),
    ("profile the CSV dataset and recommend candidate target columns", "data"),
    # ml
    ("train and compare classification models on data.csv", "ml"),
    ("predict customer churn using random forest and logistic regression", "ml"),
    ("evaluate F1 and ROC-AUC on the holdout split and explain top features", "ml"),
    ("build a regression pipeline to predict house prices", "ml"),
    ("run 5-fold cross validation and save best_model.joblib", "ml"),
    ("compute permutation feature importance for the trained model", "ml"),
    ("compare gradient boosting vs decision tree on target column", "ml"),
    ("tune and benchmark ML models for fraud detection", "ml"),
    ("fit a ridge regression model and report R2, MAE, and RMSE", "ml"),
    ("train a classifier on iris.csv and explain feature importances", "ml"),
    ("compare logistic regression and random forest accuracy on holdout", "ml"),
    ("build and evaluate a binary classification model for loan default", "ml"),
    # vision
    ("extract text using OCR from the scanned invoice PDF", "vision"),
    ("analyze error_screenshot.png and summarize the stack trace", "vision"),
    ("read the bar chart values from revenue_chart.jpg", "vision"),
    ("inspect diagram.png and describe the system architecture", "vision"),
    ("convert the table in receipt.png into structured JSON", "vision"),
    ("what error message is shown in this screenshot", "vision"),
    ("extract figures and captions from report_scan.pdf", "vision"),
    ("list all visual files and inspect image dimensions", "vision"),
    ("run OCR on scanned_contract.pdf and extract key clauses", "vision"),
    ("read the text and numbers from dashboard_capture.png", "vision"),
    ("inspect chart_q4.png and report the trend and axis labels", "vision"),
    ("parse the table from screenshot.jpg into structured rows", "vision"),
    # deploy
    ("prepare a Dockerfile and .dockerignore for api.main:app", "deploy"),
    ("generate a safe .env.example template for deployment", "deploy"),
    ("check local application health endpoint on port 8000", "deploy"),
    ("review runs.jsonl deployment logs for recent tool errors", "deploy"),
    ("write rollback instructions and a release checklist", "deploy"),
    ("package the FastAPI service in a container for staging", "deploy"),
    ("diagnose why the uvicorn container failed to start", "deploy"),
    ("prepare CI/CD deployment steps and health verification", "deploy"),
    ("create a GitHub Actions ci.yml workflow for automated testing", "deploy"),
    ("check if the local FastAPI service health endpoint returns 200", "deploy"),
    ("prepare release documentation and container startup command", "deploy"),
    ("inspect recent server logs and prepare a rollback plan", "deploy"),
    # security
    ("scan the repository for leaked API keys or hardcoded secrets", "security"),
    ("audit agent tool permissions and least-privilege boundaries", "security"),
    ("check code for eval, exec, pickle, or shell=True vulnerabilities", "security"),
    ("review requirements.txt for unpinned dependencies", "security"),
    ("verify that .env is gitignored and not in git history", "security"),
    ("run a security audit before deploying to production", "security"),
    ("check for SQL injection and unsafe deserialization risks", "security"),
    ("assess prompt injection and unsafe tool-use risks", "security"),
    ("scan project files for exposed AWS keys or GitHub tokens", "security"),
    ("audit python code for os.system and verify=False TLS issues", "security"),
    ("check dependencies and tool permissions for security gaps", "security"),
    ("review authentication and secret handling across the codebase", "security"),
]

# Multi-step workflow training pairs: (goal, ordered agents)
WORKFLOW_SEEDS: list[tuple[str, list[str]]] = [
    ("inspect churn.csv, clean missing values, and train classification models", ["data", "ml"]),
    ("profile sales.csv for outliers and build a regression model", ["data", "ml"]),
    ("clean dataset.csv, train random forest, and audit security before release", ["data", "ml", "security"]),
    ("extract the error from screenshot.png and debug the python code", ["vision", "code"]),
    ("read architecture diagram.png and implement the python module", ["vision", "code"]),
    ("research RAG chunking strategies and implement a python prototype", ["research", "code"]),
    ("research churn modeling best practices, train models on csv, and explain", ["research", "ml"]),
    ("audit the codebase for secrets and prepare a Dockerfile and CI workflow", ["security", "deploy"]),
    ("write the FastAPI endpoint, audit security, and containerize with Docker", ["code", "security", "deploy"]),
    ("inspect customer.csv, train churn model, audit security, and prepare Dockerfile", ["data", "ml", "security", "deploy"]),
    ("clean data.csv, train model, build python API, and prepare deployment", ["data", "ml", "code", "deploy"]),
    ("extract text from invoice.pdf and summarize key findings", ["vision", "research"]),
    ("analyze chart.png, inspect data.csv, and train a forecasting model", ["vision", "data", "ml"]),
    ("research security best practices and audit the codebase for secrets", ["research", "security"]),
    ("refactor app.py, scan for AST vulnerabilities, and write docker-compose.yml", ["code", "security", "deploy"]),
    ("profile dataset.csv, engineer features, tune random forest, and audit security", ["data", "ml", "security"]),
]


def _make_features():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.pipeline import FeatureUnion

    return FeatureUnion(
        [
            ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)),
        ]
    )


def _is_sensitive(text: str, agents: list[str]) -> int:
    low = text.lower()
    if any(a in _SENSITIVE_AGENTS for a in agents):
        return 1
    if any(w in low for w in ("clean ", "train ", "write ", "implement ", "refactor ", "dockerfile", "ci/cd")):
        return 1
    return 0


def _target_tier(text: str, agents: list[str]) -> str:
    low = text.lower()
    if len(agents) >= 2 or any(
        w in low for w in ("tune", "hyperparameter", "refactor", "middleware", "architecture", "production", "before deploying")
    ):
        return "pro"
    if any(w in low for w in ("list ", "what is ", "summarize ", "health", "who invented", "explain ")):
        return "fast"
    return "balanced"


def train_router(extra_samples: list[tuple[str, str]] | None = None) -> dict:
    """Train all 4 heads of the Neural Orchestrator and save to memory/router_brain.joblib."""
    global _CACHE
    import joblib
    import numpy as np
    from sklearn.model_selection import StratifiedKFold, cross_val_score
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import Pipeline

    samples = list(SEED_SAMPLES) + list(extra_samples or [])
    texts = [t for t, _ in samples]
    labels = [y for _, y in samples]

    # Head 1: Single-agent router + 5-fold stratified CV
    router_pipe = Pipeline(
        [
            ("features", _make_features()),
            (
                "mlp",
                MLPClassifier(
                    hidden_layer_sizes=(64,),
                    alpha=0.5,
                    max_iter=1000,
                    tol=1e-3,
                    random_state=42,
                ),
            ),
        ]
    )
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_scores = cross_val_score(router_pipe, texts, labels, cv=cv, scoring="accuracy")
    router_pipe.fit(texts, labels)
    train_acc = float(router_pipe.score(texts, labels))
    cv_acc = float(cv_scores.mean())

    # Head 2: Multi-step workflow predictor (multi-label over CANONICAL_ORDER)
    wf_pairs = [(t, [y]) for t, y in samples] + list(WORKFLOW_SEEDS)
    wf_texts = [t for t, _ in wf_pairs]
    Y_wf = np.array(
        [[1 if ag in ags else 0 for ag in CANONICAL_ORDER] for _, ags in wf_pairs],
        dtype=int,
    )
    wf_features = _make_features()
    X_wf = wf_features.fit_transform(wf_texts)
    wf_mlp = MLPClassifier(hidden_layer_sizes=(64, 32), alpha=0.3, max_iter=1000, tol=1e-3, random_state=42)
    wf_mlp.fit(X_wf, Y_wf)

    # Head 3: Risk / approval predictor + 5-fold CV
    y_risk = np.array([_is_sensitive(t, ags) for t, ags in wf_pairs], dtype=int)
    risk_pipe = Pipeline(
        [
            ("features", _make_features()),
            ("mlp", MLPClassifier(hidden_layer_sizes=(32,), alpha=0.5, max_iter=1000, tol=1e-3, random_state=42)),
        ]
    )
    risk_cv = float(cross_val_score(risk_pipe, wf_texts, y_risk, cv=cv, scoring="accuracy").mean())
    risk_pipe.fit(wf_texts, y_risk)

    # Head 4: Compute tier predictor (fast | balanced | pro) + 5-fold CV
    y_tier = [_target_tier(t, ags) for t, ags in wf_pairs]
    tier_pipe = Pipeline(
        [
            ("features", _make_features()),
            ("mlp", MLPClassifier(hidden_layer_sizes=(48,), alpha=0.5, max_iter=1000, tol=1e-3, random_state=42)),
        ]
    )
    tier_cv = float(cross_val_score(tier_pipe, wf_texts, y_tier, cv=cv, scoring="accuracy").mean())
    tier_pipe.fit(wf_texts, y_tier)

    BRAIN_PATH.parent.mkdir(exist_ok=True)
    payload = {
        "pipeline": router_pipe,
        "wf_features": wf_features,
        "wf_mlp": wf_mlp,
        "risk_pipe": risk_pipe,
        "tier_pipe": tier_pipe,
        "classes": list(router_pipe.classes_),
        "samples": len(samples),
        "workflow_samples": len(wf_pairs),
        "train_accuracy": round(train_acc, 4),
        "cv_accuracy": round(cv_acc, 4),
        "risk_cv_accuracy": round(risk_cv, 4),
        "tier_cv_accuracy": round(tier_cv, 4),
    }
    joblib.dump(payload, BRAIN_PATH)
    with _LOCK:
        _CACHE = payload
        _DECISION_CACHE.clear()
    return {
        "path": str(BRAIN_PATH),
        "samples": len(samples),
        "workflow_samples": len(wf_pairs),
        "classes": payload["classes"],
        "train_accuracy": payload["train_accuracy"],
        "cv_accuracy": payload["cv_accuracy"],
        "risk_cv_accuracy": payload["risk_cv_accuracy"],
        "tier_cv_accuracy": payload["tier_cv_accuracy"],
    }


def _load_brain() -> dict:
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    if BRAIN_PATH.is_file():
        import joblib

        loaded = joblib.load(BRAIN_PATH)
        if "wf_mlp" in loaded and "risk_pipe" in loaded and "tier_pipe" in loaded:
            _CACHE = loaded
            return _CACHE
    train_router()
    assert _CACHE is not None
    return _CACHE


def predict_agent(text: str, min_confidence: float = MEDIUM_CONFIDENCE) -> tuple[str | None, float]:
    """Predict the best single agent locally with Head 1."""
    if not text or not text.strip():
        return None, 0.0
    t0 = time.perf_counter()
    brain = _load_brain()
    pipe = brain["pipeline"]
    probs = pipe.predict_proba([text])[0]
    best_idx = int(probs.argmax())
    conf = float(probs[best_idx])
    agent = str(pipe.classes_[best_idx])
    record_latency("classification_ms", (time.perf_counter() - t0) * 1000.0)
    if conf >= min_confidence:
        return agent, round(conf, 4)
    return None, round(conf, 4)


def classify_with_confidence(text: str) -> dict:
    """Return cached agent + tier prediction with high/medium/low confidence band."""
    norm = (text or "").strip().lower()
    if not norm:
        return {"agent": None, "confidence": 0.0, "band": "low", "tier": "balanced"}
    now = time.time()
    with _LOCK:
        hit = _DECISION_CACHE.get(norm)
        if hit is not None and (now - hit[0]) <= _DECISION_TTL:
            _DECISION_CACHE.move_to_end(norm)
            record_cache("router", True)
            return dict(hit[1])
    record_cache("router", False)
    t0 = time.perf_counter()
    brain = _load_brain()
    probs = brain["pipeline"].predict_proba([text])[0]
    best_idx = int(probs.argmax())
    conf = round(float(probs[best_idx]), 4)
    agent = str(brain["pipeline"].classes_[best_idx])
    band = "high" if conf >= HIGH_CONFIDENCE else ("medium" if conf >= MEDIUM_CONFIDENCE else "low")
    tier_probs = brain["tier_pipe"].predict_proba([text])[0]
    tier_idx = int(tier_probs.argmax())
    tier = str(brain["tier_pipe"].classes_[tier_idx])
    record_latency("classification_ms", (time.perf_counter() - t0) * 1000.0)
    res = {"agent": agent, "confidence": conf, "band": band, "tier": tier}
    with _LOCK:
        _DECISION_CACHE[norm] = (now, res)
        if len(_DECISION_CACHE) > _DECISION_MAX:
            _DECISION_CACHE.popitem(last=False)
    return dict(res)


def predict_workflow(text: str, threshold: float = 0.65) -> list[dict] | None:
    """Predict an ordered 1-6 step agent workflow locally with Head 2.
    Returns None if confidence is too low so the LLM planner can handle it."""
    if not text or not text.strip():
        return None
    brain = _load_brain()
    X = brain["wf_features"].transform([text])
    probs = brain["wf_mlp"].predict_proba(X)[0]
    selected = [
        (CANONICAL_ORDER[i], float(probs[i]))
        for i in range(len(CANONICAL_ORDER))
        if float(probs[i]) >= threshold
    ]
    if not selected:
        return None
    if max(p for _, p in selected) < 0.75:
        return None
    selected = sorted(selected, key=lambda x: -x[1])[:6]
    ordered = [ag for ag in CANONICAL_ORDER if ag in {a for a, _ in selected}]
    gatherers = {"research", "vision", "data"}
    out = []
    seq = 1
    saw_gatherer = False
    for ag in ordered:
        if ag in gatherers:
            out.append({"agent": ag, "instruction": text, "parallel_group": 1})
            saw_gatherer = True
        else:
            if saw_gatherer and seq == 1:
                seq = 2
            out.append({"agent": ag, "instruction": text, "parallel_group": seq})
            seq += 1
    return out


def predict_risk(text: str) -> dict:
    """Predict whether a task involves side-effect tools (Head 3)."""
    if not text or not text.strip():
        return {"sensitive": False, "confidence": 0.0}
    brain = _load_brain()
    probs = brain["risk_pipe"].predict_proba([text])[0]
    p_sens = float(probs[1]) if len(probs) > 1 else float(probs[0])
    return {
        "sensitive": p_sens >= 0.5,
        "confidence": round(max(p_sens, 1.0 - p_sens), 4),
    }


def predict_tier(text: str) -> dict:
    """Predict the optimal LLM compute tier ('fast', 'balanced', 'pro') with Head 4."""
    if not text or not text.strip():
        return {"tier": "balanced", "confidence": 0.0}
    brain = _load_brain()
    pipe = brain["tier_pipe"]
    probs = pipe.predict_proba([text])[0]
    best_idx = int(probs.argmax())
    return {
        "tier": str(pipe.classes_[best_idx]),
        "confidence": round(float(probs[best_idx]), 4),
    }


def predict_all(text: str) -> dict:
    """Run all 4 Neural Orchestrator heads on a prompt."""
    agent, agent_conf = predict_agent(text)
    workflow = predict_workflow(text)
    risk = predict_risk(text)
    tier = predict_tier(text)
    return {
        "agent": agent,
        "agent_confidence": agent_conf,
        "workflow": [s["agent"] for s in workflow] if workflow else None,
        "risk": risk,
        "tier": tier,
    }


def load_log_samples(max_samples: int = 200) -> list[tuple[str, str]]:
    """Extract clean (task, agent) pairs from logs/runs.jsonl for self-training."""
    if not LOG_PATH.is_file():
        return []
    seen = {t.strip().lower() for t, _ in SEED_SAMPLES}
    out: list[tuple[str, str]] = []
    for line in LOG_PATH.read_text(encoding="utf-8", errors="ignore").splitlines():
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        agent = rec.get("agent")
        task = str(rec.get("task") or "").strip()
        answer = str(rec.get("answer") or "")
        if (
            agent in _VALID_AGENTS
            and len(task) >= 8
            and int(rec.get("tool_errors") or 0) == 0
            and not answer.startswith(("Stopped:", "Approval required"))
        ):
            key = task.lower()
            if key not in seen:
                seen.add(key)
                out.append((task, agent))
    return out[-max_samples:]


def train_from_logs() -> dict:
    """Retrain the Neural Orchestrator using seed samples plus clean past runs."""
    extra = load_log_samples()
    info = train_router(extra_samples=extra)
    info["log_samples"] = len(extra)
    return info


def brain_status() -> dict:
    """Return metadata about the trained 3-head Neural Orchestrator."""
    if not BRAIN_PATH.is_file() and _CACHE is None:
        return {"trained": False, "path": str(BRAIN_PATH)}
    brain = _load_brain()
    return {
        "trained": True,
        "path": str(BRAIN_PATH),
        "samples": brain.get("samples", 0),
        "workflow_samples": brain.get("workflow_samples", 0),
        "classes": brain.get("classes", []),
        "train_accuracy": brain.get("train_accuracy", 0.0),
        "cv_accuracy": brain.get("cv_accuracy", 0.0),
        "risk_cv_accuracy": brain.get("risk_cv_accuracy", 0.0),
        "tier_cv_accuracy": brain.get("tier_cv_accuracy", 0.0),
    }
