# 13 — Glossary of Technical Terminology

- **AIMD (Additive Increase / Multiplicative Decrease)**: Concurrency control algorithm in `core/resource_manager.py` that grows the request window slowly on success and halves it on rate-limit errors.
- **Assisted Mode**: NIC 2.0 deployment mode (`nic/config/settings.py`) where high/medium-confidence, in-distribution predictions guide `model_tier` and `agent` selection.
- **BM25**: Sparse lexical keyword ranking algorithm (`rag/retriever.py`) scoring exact term/symbol matches alongside dense vector search.
- **Brier Score**: Mean squared error between predicted probability vectors and one-hot ground truth (`0.1642` for NIC 2.0).
- **CIE (Context Intelligence Engine)**: Subsystem (`cie/`) that classifies, retrieves, deduplicates, compresses, and token-budgets per-agent context from 3 isolated memory layers.
- **Circuit Breaker**: Reliability pattern (`core/reliability.py`) that trips open after 3 consecutive provider failures for `20s` to prevent cascading timeouts.
- **Constrained LinUCB**: Disjoint linear Upper Confidence Bound contextual bandit (`nic/bandits/contextual_bandit.py`) constrained by `allowed_arms()` safety rules.
- **DAG (Directed Acyclic Graph)**: Dependency graph of `PlanNode`s executed in parallel topological stages by `ExecutionEngine` (`core/execution_engine.py`).
- **ECE (Expected Calibration Error)**: Weighted average difference between predicted confidence and empirical accuracy across probability bins (`0.0975` for NIC 2.0 vs `0.2946` for Router v1).
- **Focal Loss**: Cross-entropy variant $(1-p_t)^\gamma \log(p_t)$ (`nic/models/multitask_net.py:87`) focusing training on hard/ambiguous examples.
- **MiniLM (`all-MiniLM-L6-v2`)**: Compact 384-dim SentenceTransformer producing dense semantic embeddings in `SemanticEncoder` and `EmbeddingService`.
- **NMO (Neural Model Orchestrator)**: NETRA 2.0 orchestrator (`nmo/nmo_engine.py`) coordinating model selection, budgets, and DAG stages.
- **OOD (Out-of-Distribution)**: Inputs dissimilar to training data (`max_cosine_sim < 0.25` or `entropy > 0.80`), triggering safe fallback (`nic/confidence/calibration.py`).
- **RBAC (Role-Based Access Control)**: `viewer < runner < admin` permission enforcement (`core/rbac.py`).
- **RRF (Reciprocal Rank Fusion)**: Rank-aggregation formula combining BM25 and dense vector search results (`rag/retriever.py`).
- **Shadow Mode**: Safe evaluation mode where NIC 2.0 runs and logs telemetry (`logs/nic_shadow.jsonl`) without overriding production routing.
- **SSE (Server-Sent Events)**: Unidirectional HTTP streaming (`text/event-stream`) used by `/search/stream`, `/jobs/{id}/stream`, and `/v2/orchestrate/stream`.
- **Temperature Scaling**: Post-hoc logit scaling $z/T$ (`nic/confidence/calibration.py:56`) to calibrate softmax probabilities.
