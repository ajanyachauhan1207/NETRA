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


def _target_search(text: str, agents: list[str]) -> int:
    low = text.lower()
    if "research" in agents or any(w in low for w in ("search", "recent", "latest", "compare", "papers", "who invented", "documentation", "best practices")):
        return 1
    return 0


def _target_memory(text: str, agents: list[str]) -> int:
    low = text.lower()
    if any(w in low for w in ("memory", "past", "previous", "history", "logs", "runs.jsonl", "project", "repository", "repo")):
        return 1
    return 0


def _target_complexity(text: str, agents: list[str]) -> str:
    low = text.lower()
    if len(agents) >= 2 or any(w in low for w in ("tune", "pipeline", "architecture", "production", "multi", "forecast", "audit")):
        return "high"
    if any(w in low for w in ("what is", "who invented", "list ", "explain ", "health", "simple")):
        return "low"
    return "medium"


def _target_intent(text: str, agents: list[str]) -> str:
    if len(agents) >= 2:
        return "multi_step_workflow"
    mapping = {
        "research": "web_research",
        "code": "coding",
        "data": "data_analysis",
        "ml": "ml_modeling",
        "vision": "vision_ocr",
        "deploy": "ops_deploy",
        "security": "security_audit",
    }
    return mapping.get(agents[0] if agents else "research", "simple_qa")


def _clean_dedupe_samples(samples: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Remove duplicates, empty, or noisy examples while preserving class balance."""
    seen: set[str] = set()
    cleaned: list[tuple[str, str]] = []
    for text, label in samples:
        t = " ".join(str(text or "").split())
        if len(t) < 6 or label not in _VALID_AGENTS:
            continue
        key = t.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append((t, label))
    return cleaned


def _compute_ece(probs, y_true, classes: list[str], n_bins: int = 5) -> float:
    """Expected Calibration Error across confidence bins."""
    import numpy as np

    if len(y_true) == 0:
        return 0.0
    class_to_idx = {c: i for i, c in enumerate(classes)}
    pred_idx = np.argmax(probs, axis=1)
    confs = np.max(probs, axis=1)
    correct = np.array([1.0 if classes[pred_idx[i]] == y_true[i] else 0.0 for i in range(len(y_true))])
    ece = 0.0
    for b in range(n_bins):
        lo, hi = b / n_bins, (b + 1) / n_bins
        mask = (confs >= lo) & (confs <= hi if b == n_bins - 1 else confs < hi)
        if np.any(mask):
            acc_b = float(np.mean(correct[mask]))
            conf_b = float(np.mean(confs[mask]))
            ece += (float(np.sum(mask)) / len(y_true)) * abs(acc_b - conf_b)
    return round(float(ece), 4)


def _versions_dir() -> Path:
    return BRAIN_PATH.parent / "router_versions"


def _load_manifest() -> dict:
    mp = _versions_dir() / "manifest.json"
    if mp.is_file():
        try:
            return json.loads(mp.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"active_version": None, "versions": []}


def _save_manifest(manifest: dict) -> None:
    vdir = _versions_dir()
    vdir.mkdir(parents=True, exist_ok=True)
    (vdir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def train_router(extra_samples: list[tuple[str, str]] | None = None, force: bool = True) -> dict:
    """Train multi-task Neural Intelligence Engine with validation, versioning & gated rollout."""
    global _CACHE
    import joblib
    import numpy as np
    from sklearn.metrics import precision_recall_fscore_support
    from sklearn.model_selection import StratifiedKFold, cross_val_predict, cross_val_score
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import Pipeline

    samples = _clean_dedupe_samples(list(SEED_SAMPLES) + list(extra_samples or []))
    texts = [t for t, _ in samples]
    labels = [y for _, y in samples]

    # Shared lightweight TF-IDF feature union (word + char_wb)
    shared_features = _make_features()
    X_shared = shared_features.fit_transform(texts)

    # Head 1: Single-agent router + 5-fold stratified CV (leakage-free Pipeline)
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
    cv_probs = cross_val_predict(router_pipe, texts, labels, cv=cv, method="predict_proba")
    router_pipe.fit(texts, labels)
    classes = list(router_pipe.classes_)
    cv_preds = [classes[int(i)] for i in np.argmax(cv_probs, axis=1)]
    train_acc = float(router_pipe.score(texts, labels))
    cv_acc = float(np.mean([p == y for p, y in zip(cv_preds, labels)]))
    prec, rec, f1, _ = precision_recall_fscore_support(labels, cv_preds, average="macro", zero_division=0)
    ece = _compute_ece(cv_probs, labels, classes)

    # Shared-feature fast agent MLP (matches router_pipe predictions on X_shared)
    agent_mlp = MLPClassifier(hidden_layer_sizes=(64,), alpha=0.5, max_iter=1000, tol=1e-3, random_state=42)
    agent_mlp.fit(X_shared, labels)

    # Multi-task training pairs (single + multi-step workflow)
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

    # Head 3: Risk / approval predictor
    y_risk = np.array([_is_sensitive(t, ags) for t, ags in wf_pairs], dtype=int)
    risk_pipe = Pipeline(
        [
            ("features", _make_features()),
            ("mlp", MLPClassifier(hidden_layer_sizes=(32,), alpha=0.5, max_iter=1000, tol=1e-3, random_state=42)),
        ]
    )
    risk_cv = float(cross_val_score(risk_pipe, wf_texts, y_risk, cv=cv, scoring="accuracy").mean())
    risk_pipe.fit(wf_texts, y_risk)

    # Head 4: Compute tier predictor (fast | balanced | pro)
    y_tier = [_target_tier(t, ags) for t, ags in wf_pairs]
    tier_pipe = Pipeline(
        [
            ("features", _make_features()),
            ("mlp", MLPClassifier(hidden_layer_sizes=(48,), alpha=0.5, max_iter=1000, tol=1e-3, random_state=42)),
        ]
    )
    tier_cv = float(cross_val_score(tier_pipe, wf_texts, y_tier, cv=cv, scoring="accuracy").mean())
    tier_pipe.fit(wf_texts, y_tier)

    # Heads 5-8 on shared X_wf: Search requirement, Memory requirement, Complexity, Intent
    y_search = np.array([_target_search(t, ags) for t, ags in wf_pairs], dtype=int)
    search_mlp = MLPClassifier(hidden_layer_sizes=(32,), alpha=0.5, max_iter=800, tol=1e-3, random_state=42)
    search_cv = float(cross_val_score(search_mlp, X_wf, y_search, cv=cv, scoring="accuracy").mean())
    search_mlp.fit(X_wf, y_search)

    y_memory = np.array([_target_memory(t, ags) for t, ags in wf_pairs], dtype=int)
    memory_mlp = MLPClassifier(hidden_layer_sizes=(24,), alpha=0.5, max_iter=800, tol=1e-3, random_state=42)
    memory_mlp.fit(X_wf, y_memory)

    y_comp = [_target_complexity(t, ags) for t, ags in wf_pairs]
    complexity_mlp = MLPClassifier(hidden_layer_sizes=(32,), alpha=0.5, max_iter=800, tol=1e-3, random_state=42)
    complexity_cv = float(cross_val_score(complexity_mlp, X_wf, y_comp, cv=cv, scoring="accuracy").mean())
    complexity_mlp.fit(X_wf, y_comp)

    y_intent = [_target_intent(t, ags) for t, ags in wf_pairs]
    intent_mlp = MLPClassifier(hidden_layer_sizes=(48,), alpha=0.5, max_iter=800, tol=1e-3, random_state=42)
    intent_mlp.fit(X_wf, y_intent)

    manifest = _load_manifest()
    next_ver = len(manifest["versions"]) + 1
    ver_name = f"v{next_ver}"

    payload = {
        "version": ver_name,
        "pipeline": router_pipe,
        "shared_features": shared_features,
        "agent_mlp": agent_mlp,
        "wf_features": wf_features,
        "wf_mlp": wf_mlp,
        "risk_pipe": risk_pipe,
        "tier_pipe": tier_pipe,
        "search_mlp": search_mlp,
        "memory_mlp": memory_mlp,
        "complexity_mlp": complexity_mlp,
        "intent_mlp": intent_mlp,
        "classes": classes,
        "samples": len(samples),
        "workflow_samples": len(wf_pairs),
        "train_accuracy": round(train_acc, 4),
        "cv_accuracy": round(cv_acc, 4),
        "cv_precision": round(float(prec), 4),
        "cv_recall": round(float(rec), 4),
        "cv_f1": round(float(f1), 4),
        "ece": ece,
        "risk_cv_accuracy": round(risk_cv, 4),
        "tier_cv_accuracy": round(tier_cv, 4),
        "search_cv_accuracy": round(search_cv, 4),
        "complexity_cv_accuracy": round(complexity_cv, 4),
    }

    # Save versioned artifact
    vdir = _versions_dir()
    vdir.mkdir(parents=True, exist_ok=True)
    ver_path = vdir / f"router_{ver_name}.joblib"
    joblib.dump(payload, ver_path)

    prev_active = next(
        (v for v in manifest["versions"] if v["version"] == manifest.get("active_version")),
        None,
    )
    improved = (
        prev_active is None
        or payload["cv_f1"] >= float(prev_active.get("cv_f1", 0.0))
        or payload["cv_accuracy"] >= float(prev_active.get("cv_accuracy", 0.0))
    )
    deploy = force or improved or not BRAIN_PATH.is_file()

    entry = {
        "version": ver_name,
        "path": str(ver_path),
        "samples": payload["samples"],
        "cv_accuracy": payload["cv_accuracy"],
        "cv_f1": payload["cv_f1"],
        "ece": payload["ece"],
        "deployed": deploy,
        "created_at": round(time.time(), 2),
    }
    manifest["versions"].append(entry)
    if deploy:
        manifest["active_version"] = ver_name
        BRAIN_PATH.parent.mkdir(exist_ok=True)
        joblib.dump(payload, BRAIN_PATH)
        with _LOCK:
            _CACHE = payload
            _DECISION_CACHE.clear()
    _save_manifest(manifest)

    return {
        "version": ver_name,
        "deployed": deploy,
        "path": str(BRAIN_PATH),
        "samples": len(samples),
        "workflow_samples": len(wf_pairs),
        "classes": payload["classes"],
        "train_accuracy": payload["train_accuracy"],
        "cv_accuracy": payload["cv_accuracy"],
        "cv_precision": payload["cv_precision"],
        "cv_recall": payload["cv_recall"],
        "cv_f1": payload["cv_f1"],
        "ece": payload["ece"],
        "risk_cv_accuracy": payload["risk_cv_accuracy"],
        "tier_cv_accuracy": payload["tier_cv_accuracy"],
        "search_cv_accuracy": payload["search_cv_accuracy"],
        "complexity_cv_accuracy": payload["complexity_cv_accuracy"],
    }


def list_router_versions() -> dict:
    """Return all saved router versions and comparison metrics."""
    return _load_manifest()


def rollback_router(version: str | None = None) -> dict:
    """Roll back the active neural router to a prior saved version."""
    global _CACHE
    import joblib

    manifest = _load_manifest()
    versions = manifest.get("versions") or []
    if not versions:
        raise ValueError("No saved router versions available for rollback.")
    target = None
    if version:
        target = next((v for v in versions if v["version"] == version), None)
    else:
        active = manifest.get("active_version")
        prior = [v for v in versions if v["version"] != active]
        target = prior[-1] if prior else versions[-1]
    if target is None or not Path(target["path"]).is_file():
        raise ValueError(f"Router version not found: {version}")
    payload = joblib.load(target["path"])
    BRAIN_PATH.parent.mkdir(exist_ok=True)
    joblib.dump(payload, BRAIN_PATH)
    manifest["active_version"] = target["version"]
    _save_manifest(manifest)
    with _LOCK:
        _CACHE = payload
        _DECISION_CACHE.clear()
    return {"rolled_back_to": target["version"], "cv_accuracy": target.get("cv_accuracy"), "cv_f1": target.get("cv_f1")}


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


def select_resource_aware_tier(base_tier: str, complexity: str = "medium") -> str:
    """Select the cheapest/fastest Gemini tier suitable for complexity & current API health."""
    from core.telemetry import snapshot as telemetry_snapshot

    tier = base_tier if base_tier in ("fast", "balanced", "pro") else "balanced"
    if complexity == "low" and tier == "balanced":
        tier = "fast"
    elif complexity == "high" and tier == "fast":
        tier = "balanced"

    try:
        snap = telemetry_snapshot()
        retries = int(snap.get("counters", {}).get("retries_total", 0))
        if retries >= 5 and tier == "pro" and complexity != "high":
            tier = "balanced"
    except Exception:
        pass
    return tier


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


def predict_execution_strategy(text: str) -> dict:
    """Multi-task prediction across all 8 routing & execution decisions in one pass."""
    norm = (text or "").strip().lower()
    if not norm:
        return {
            "intent": "simple_qa",
            "agent": "research",
            "confidence": 0.0,
            "band": "low",
            "tier": "fast",
            "needs_search": False,
            "search_prob": 0.0,
            "complexity": "low",
            "needs_memory": False,
            "memory_prob": 0.0,
            "multi_agent": False,
            "workflow": None,
        }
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

    # Agent prediction (Head 1)
    probs = brain["pipeline"].predict_proba([text])[0]
    best_idx = int(probs.argmax())
    conf = round(float(probs[best_idx]), 4)
    agent = str(brain["pipeline"].classes_[best_idx])
    band = "high" if conf >= HIGH_CONFIDENCE else ("medium" if conf >= MEDIUM_CONFIDENCE else "low")

    # Tier prediction (Head 4)
    tier_probs = brain["tier_pipe"].predict_proba([text])[0]
    raw_tier = str(brain["tier_pipe"].classes_[int(tier_probs.argmax())])

    # Shared wf_features pass for workflow + search + memory + complexity + intent
    X_wf = brain["wf_features"].transform([text])
    wf_probs = brain["wf_mlp"].predict_proba(X_wf)[0]
    selected_wf = [
        (CANONICAL_ORDER[i], float(wf_probs[i]))
        for i in range(len(CANONICAL_ORDER))
        if float(wf_probs[i]) >= 0.65
    ]
    multi_agent = len(selected_wf) >= 2 and max(p for _, p in selected_wf) >= 0.75

    if "search_mlp" in brain:
        s_probs = brain["search_mlp"].predict_proba(X_wf)[0]
        search_prob = round(float(s_probs[1]) if len(s_probs) > 1 else float(s_probs[0]), 4)
        needs_search = search_prob >= 0.5
    else:
        needs_search = agent == "research"
        search_prob = 0.7 if needs_search else 0.2

    if "memory_mlp" in brain:
        m_probs = brain["memory_mlp"].predict_proba(X_wf)[0]
        memory_prob = round(float(m_probs[1]) if len(m_probs) > 1 else float(m_probs[0]), 4)
        needs_memory = memory_prob >= 0.5
    else:
        needs_memory = False
        memory_prob = 0.2

    if "complexity_mlp" in brain:
        c_probs = brain["complexity_mlp"].predict_proba(X_wf)[0]
        complexity = str(brain["complexity_mlp"].classes_[int(c_probs.argmax())])
    else:
        complexity = "high" if multi_agent else "medium"

    if "intent_mlp" in brain:
        i_probs = brain["intent_mlp"].predict_proba(X_wf)[0]
        intent = str(brain["intent_mlp"].classes_[int(i_probs.argmax())])
    else:
        intent = _target_intent(text, [agent])

    tier = select_resource_aware_tier(raw_tier, complexity=complexity)
    record_latency("classification_ms", (time.perf_counter() - t0) * 1000.0)

    res = {
        "intent": intent,
        "agent": agent,
        "confidence": conf,
        "band": band,
        "tier": tier,
        "needs_search": needs_search,
        "search_prob": search_prob,
        "complexity": complexity,
        "needs_memory": needs_memory,
        "memory_prob": memory_prob,
        "multi_agent": multi_agent,
        "workflow": [a for a, _ in sorted(selected_wf, key=lambda x: -x[1])] if multi_agent else None,
    }
    with _LOCK:
        _DECISION_CACHE[norm] = (now, res)
        if len(_DECISION_CACHE) > _DECISION_MAX:
            _DECISION_CACHE.popitem(last=False)
    return dict(res)


def classify_with_confidence(text: str) -> dict:
    """Return cached multi-task classification with high/medium/low confidence band."""
    return predict_execution_strategy(text)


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
    """Run all Neural Orchestrator heads on a prompt."""
    strat = predict_execution_strategy(text)
    workflow = predict_workflow(text)
    risk = predict_risk(text)
    return {
        "agent": strat["agent"] if strat["confidence"] >= MEDIUM_CONFIDENCE else None,
        "agent_confidence": strat["confidence"],
        "intent": strat["intent"],
        "complexity": strat["complexity"],
        "needs_search": strat["needs_search"],
        "needs_memory": strat["needs_memory"],
        "multi_agent": strat["multi_agent"],
        "band": strat["band"],
        "workflow": [s["agent"] for s in workflow] if workflow else None,
        "risk": risk,
        "tier": {"tier": strat["tier"], "confidence": strat["confidence"]},
    }


def load_log_samples(max_samples: int = 200) -> list[tuple[str, str]]:
    """Extract clean (task, agent) pairs from logs/runs.jsonl + validated routing outcomes."""
    from core.router_outcomes import load_validated_samples

    seen = {t.strip().lower() for t, _ in SEED_SAMPLES}
    out: list[tuple[str, str]] = []
    if LOG_PATH.is_file():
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
    for task, agent in load_validated_samples(_VALID_AGENTS, max_samples=max_samples):
        key = task.lower()
        if key not in seen:
            seen.add(key)
            out.append((task, agent))
    return out[-max_samples:]


def train_from_logs(force: bool = False) -> dict:
    """Offline validated retraining: deploys only if accuracy/F1 matches or beats active model."""
    extra = load_log_samples()
    info = train_router(extra_samples=extra, force=force)
    info["log_samples"] = len(extra)
    return info


def brain_status() -> dict:
    """Return metadata & validation metrics about the active Neural Intelligence Engine."""
    if not BRAIN_PATH.is_file() and _CACHE is None:
        return {"trained": False, "path": str(BRAIN_PATH)}
    brain = _load_brain()
    manifest = _load_manifest()
    return {
        "trained": True,
        "version": brain.get("version", "v1"),
        "path": str(BRAIN_PATH),
        "samples": brain.get("samples", 0),
        "workflow_samples": brain.get("workflow_samples", 0),
        "classes": brain.get("classes", []),
        "train_accuracy": brain.get("train_accuracy", 0.0),
        "cv_accuracy": brain.get("cv_accuracy", 0.0),
        "cv_precision": brain.get("cv_precision", 0.0),
        "cv_recall": brain.get("cv_recall", 0.0),
        "cv_f1": brain.get("cv_f1", 0.0),
        "ece": brain.get("ece", 0.0),
        "risk_cv_accuracy": brain.get("risk_cv_accuracy", 0.0),
        "tier_cv_accuracy": brain.get("tier_cv_accuracy", 0.0),
        "search_cv_accuracy": brain.get("search_cv_accuracy", 0.0),
        "complexity_cv_accuracy": brain.get("complexity_cv_accuracy", 0.0),
        "versions": manifest.get("versions", []),
    }
