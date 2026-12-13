# 04 — Machine Learning Models Deep Dive (All 8 Verified Models)

NETRA combines **pretrained semantic/LLM inference** with **locally trained classical ML, deep learning, calibration, and reinforcement-learning (contextual bandit) models**.

---

## Model 1 — Legacy Neural Router v1 (`core/neural_router.py`)
- **Purpose & Problem**: Fast local routing (`research`, `code`, `data`, `ml`, `vision`, `deploy`, `security`) + risk & tier prediction without calling an LLM on high-confidence prompts.
- **ML Category**: Classical NLP (TF-IDF character/word n-grams) + scikit-learn MLP/linear classifier (`memory/router_brain.joblib`).
- **Measured Performance ([phase9_benchmark.json](file:///d:/netra/datasets/evaluation/phase9_benchmark.json))**:
  - Test Accuracy: **0.8511** (`95% CI [0.7447, 0.9574]`)
  - Test Macro-F1: **0.8509**
  - Test ECE: **0.2946**, Brier: **0.3462** (severely overconfident!)
  - Inference: **0.2348 ms/sample**
- **Limitation**: TF-IDF fails on paraphrases/synonyms outside training vocabulary and suffers poor calibration (`ECE = 0.2946`), motivating NIC 2.0.

---

## Model 2 — Semantic Understanding Encoder (`nic/encoders/semantic_encoder.py`)
- **Purpose & Problem**: Convert variable-length user prompts into dense, meaning-preserving vectors fused with structural signals.
- **ML Category**: Pretrained Transformer Embedding (`all-MiniLM-L6-v2`, 384-dim) + 11 engineered features → **395-dim fused vector** (`encode_fused()`).
- **11 Structured Features (`FEATURE_KEYS` @ L13–39)**: `char_len/200`, `word_count/35`, `question_mark`, `multi_clause/4`, `has_code_ext`, `has_data_ext`, `has_image_ext`, `has_ml_kw`, `has_deploy_kw`, `has_security_kw`, `has_search_kw`.
- **Caching & Fallback**: OrderedDict LRU cache (`512` entries) cuts single-query latency from **23.5 ms** (uncached) to **1.621 ms** (cached) ([phase3_understanding.json](file:///d:/netra/datasets/evaluation/phase3_understanding.json)). Falls back to `HashingVectorizer` if `sentence-transformers` is unavailable.

---

## Model 3 — Semantic Understanding Probe (`nic/encoders/understanding.py`)
- **Purpose**: Linear probe (`SemanticUnderstandingProbe`, `model_artifacts/semantic_understanding.joblib`) verifying whether MiniLM+structured embeddings linearly separate agent, complexity, and search labels.
- **Measured Performance (`phase3_understanding.json`)**:
  - Test Agent Accuracy: **0.8947**, Macro-F1: **0.8748**
  - Test Search Accuracy: **0.9474**, Complexity Accuracy: **0.5789**

---

## Model 4 — LightGBM Routing Baseline (`nic/models/lightgbm_baseline.py`)
- **Purpose**: Strong tabular/gradient-boosted tree benchmark (`model_artifacts/lightgbm_baseline.joblib`) predicting agent & tier on fused embeddings.
- **Measured Performance ([phase2_baseline.json](file:///d:/netra/datasets/evaluation/phase2_baseline.json))**:
  - Val Accuracy: **0.8571** (`Macro-F1 0.8499`) | Test Accuracy: **0.7872** (`Macro-F1 0.7869`)
  - Tier Test Accuracy: **0.7021** | Fit: **717.33 ms**, Inference: **0.1546 ms/sample**
- **Trade-off**: Trains separate trees per task rather than sharing representations across 10 correlated decisions.

---

## Model 5 — MultiTaskNICNet (`nic/models/multitask_net.py`)
- **Purpose**: Unified PyTorch neural network predicting all routing, execution, and resource targets in one `0.0369 ms` forward pass (`model_artifacts/nic_multitask.pt`).
- **Architecture (`MultiTaskNICNet` @ L35–75)**:
  - **Shared Trunk**: `Linear(in_dim -> 128) -> LayerNorm -> GELU -> Dropout(0.15) -> Linear(128 -> 96) -> LayerNorm -> GELU`
  - **10 Heads**: `intent` (multi-class), `agent` (7 classes), `multi_agent` (7-dim BCE), `tier` (3), `search` (3: `none/targeted/deep`), `memory` (1), `exec_mode` (3: `direct/single_agent/multi_agent`), `complexity` (3), `latency` (scalar), `tokens` (scalar), `quality` (sigmoid scalar).
- **Losses**: `FocalLoss(gamma=1.5)` / smoothed class-weighted CrossEntropy + `masked_smooth_l1` for optional regression labels.
- **Measured Performance ([phase4_multitask.json](file:///d:/netra/datasets/evaluation/phase4_multitask.json))**:
  - Agent Test Accuracy: **0.8936**, Macro-F1: **0.8867**
  - Multi-Agent Micro-F1: **0.9000**, Search Accuracy: **0.9149**, Tier: **0.7660**, Intent: **0.7872**

---

## Model 6 — Predictive Performance Network (`nic/performance/predictor.py`)
- **Purpose**: Predict per-stage latency (`model`, `search`, `memory`, `agent`, `total_ms`) and `tokens` *before* execution.
- **Features (11-dim `@ L36`)**: One-hot `tier` (3), `complexity` (3), `search_needed`, `search_deep`, `needs_memory`, `multi_agent`, `min(2.0, char_len/150)`.
- **Model Selection ([nic2_phase3_perf.json](file:///d:/netra/datasets/evaluation/nic2_phase3_perf.json))**: 5-fold CV compared Ridge, GradientBoostingRegressor (`GBR`), and LightGBM on 23 observed samples — **GBR won** both latency (`CV MAE 17,538.9 ms`) and tokens (`CV MAE 4,555.97`), persisted to `model_artifacts/perf_predictor.joblib`. Blends with live `core/telemetry.py` averages when `estimation_source = "telemetry_adjusted"`.

---

## Model 7 — Confidence Calibration & OOD Engine (`nic/confidence/calibration.py`)
- **Purpose**: Prevent overconfident errors and detect out-of-distribution (gibberish/unseen) prompts (`model_artifacts/nic_calibration.joblib`).
- **Calibration**: Compares `raw`, `TemperatureScaler` (LBFGS NLL optimization with **`T >= 1.0` guard** against small-val over-sharpening), and `PlattCalibrator` (multiclass LogisticRegression).
  - **Result ([phase6_calibration.json](file:///d:/netra/datasets/evaluation/phase6_calibration.json))**: Raw/guarded `T=1.0` achieved **Test ECE = 0.0975** & **Brier = 0.1642** (vs. `0.2946` ECE in Router v1!).
- **OOD Detector (`OODDetector` @ L110)**: Flags `is_ood = True` when `max_cosine_sim(emb, train_embeddings) < sim_threshold` (learned `0.1799`, serving default `0.25`) OR normalized predictive entropy `> 0.80`.

---

## Model 8 — Constrained LinUCB Contextual Bandit (`nic/bandits/contextual_bandit.py`)
- **Purpose**: Online trade-off optimization between quality, latency, token cost, and failure across **6 `(tier, search)` arms** (`EXECUTION_ARMS` @ L12).
- **Hard Constraints (`allowed_arms` @ L39)**: High complexity forbids `"fast"` tier; `requires_search=True` forbids `"none"` search.
- **6-dim Context (`build_context` @ L71)**: `[low, medium, high, needs_search, needs_memory, min(1, char_len/200)*confidence]`.
- **Measured Simulation ([phase7_bandit.json](file:///d:/netra/datasets/evaluation/phase7_bandit.json))**: Over 350 episodes, `linucb_last50_avg_reward = 0.7965` vs `static_balanced_avg_reward = 0.7840`. Currently runs **shadow-only** in serving unless `deployment_mode == "active"`.
