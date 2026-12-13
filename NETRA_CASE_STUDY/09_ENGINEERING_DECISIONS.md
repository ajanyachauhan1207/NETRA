# 09 — Engineering Decisions & Architectural Trade-Offs

## 1. Why Multiple Small Models Instead of One Monolith or LLM-Only Routing?
- **Problem**: Calling a frontier LLM just to route a query adds `400–1500 ms` latency and API cost. Conversely, a single TF-IDF classifier (`Router v1`) had `0.2946` ECE (badly calibrated) and couldn't predict latency, tokens, or OOD inputs.
- **Decision**: Pair a **pretrained frozen MiniLM encoder** (generalizes to unseen synonyms) with a **tiny 10-head PyTorch MLP (`MultiTaskNICNet`, `0.037 ms` forward)**, **GBR performance regressors** (tabular tree strengths on numeric/categorical execution features), **post-hoc Temperature + Cosine OOD**, and **Constrained LinUCB** (online adaptation without retraining the neural trunk).

## 2. Why Guard Temperature Scaling (`T >= 1.0`)?
- On small validation sets (`n = 28`), unconstrained L-BFGS can learn `T < 1.0`, making probabilities *sharper* and causing dangerous overconfidence on borderline test queries. Enforcing `T >= 1.0` (`nic/serving/adapter.py:74`) guarantees calibration only softens overconfident logits.

## 3. Why Keep `core/orchestrator.py` (v1) and `nmo/` (v2) Coexisting?
- **Trade-off**: Preserves 100% backward compatibility with the live React UI (`/search/stream`, `/jobs/*`) while allowing `NMOEngine` + `ExecutionEngine` + `CIE` + `RAG` (`/v2/*`, `/rag/*`) to be built and benchmarked incrementally without breaking production UX.
- **Debt**: Creates two parallel execution paths (`core/orchestrator.py` vs `nmo/nmo_engine.py`) that should eventually converge.

## 4. Known Technical Debt & Weaknesses (Source-Verified)
1. **Duplicated Code in `agents/eval_agent.py`**: Contains two copies of evaluation helpers and `class EvaluationAgent` (lines `27–225` and `258–446`).
2. **Small Training Dataset (`187` cleaned rows)**: Limits multi-task regression accuracy on `latency` and `tokens` (`nic2_phase3_perf.json` had `23` measured samples), requiring `masked_smooth_l1` and GBR fallback.
3. **Unbounded In-Memory Rate Limiter**: `_RATE_BUCKETS` in `api/main.py:91` is process-local and never evicts old keys.
4. **Cold-Start MiniLM/PyTorch Spike**: Without background warmup (`api/main.py:63`), initial shadow requests saw `11s–57s` routing latency spikes ([reports/nic2_phase1_shadow_validation.md](file:///d:/netra/reports/nic2_phase1_shadow_validation.md)).
