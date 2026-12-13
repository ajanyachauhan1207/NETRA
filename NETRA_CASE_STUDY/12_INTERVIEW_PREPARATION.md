# 12 — Technical Interview & Defense Question Bank

## Beginner & System Flow
1. **What problem does NETRA NIC 2.0 solve?**  
   *Answer*: Routing every prompt to the largest LLM (`pro`) or running all agents wastes latency and quota. NIC 2.0 predicts agent, tier, search strategy, latency, tokens, and OOD risk locally in ~`1.6–23.5 ms` (`SemanticEncoder` + `MultiTaskNICNet`) before LLM execution (`nic/serving/adapter.py`).
2. **How does the React frontend communicate with FastAPI?**  
   *Answer*: Via REST + HTTP Server-Sent Events (`POST /search/stream`, `POST /jobs` + `GET /jobs/{id}/stream` in `apps/frontend/src/lib/netra.ts`). There are no WebSockets.

## Intermediate ML & Engineering
3. **Why use `MultiTaskNICNet` alongside `PredictivePerformanceNetwork` (GBR)?**  
   *Answer*: `MultiTaskNICNet` excels at dense semantic classification across 10 correlated heads (`0.8936` agent accuracy, `0.8867` macro-F1), while `GBR` handles tabular execution features (`tier`, `complexity`, `search`, `multi_agent`) better on small observed telemetry (`n = 23`), blending with live `core/telemetry.py` stats.
4. **How do you prevent data leakage in NIC 2.0?**  
   *Answer*: `nic/feedback/dataset_builder.py` deduplicates normalized prompts (`24` duplicates removed from `211` → `187`) *before* stratified `train (112) / val (28) / test (47)` splitting (`split_manifest.json`). Temperature scaling and OOD thresholds are fit on `val`, never `test`.

## Advanced ML, Math & Trade-Offs
5. **Why did Router v1 (`0.8511` accuracy) need replacing by NIC 2.0?**  
   *Answer*: Router v1's TF-IDF MLP had `ECE = 0.2946` (severely overconfident), could not generalize well to out-of-vocabulary paraphrases, and lacked OOD detection or multi-task search/tier/resource heads. NIC 2.0 cut test ECE to `0.0975` (`phase6_calibration.json`) and added cosine+entropy OOD gating.
6. **How does NETRA handle gibberish or uncertain prompts?**  
   *Answer*: `OODDetector` (`nic/confidence/calibration.py`) checks `max_cosine_sim < sim_threshold` (`0.25` serving) and normalized entropy `> 0.80`. Even if raw softmax is `0.9352`, OOD prompts are forced to `confidence_band = "low"` and `fallback = "llm_fast_router"` (`reports/nic2_phase1_shadow_validation.md`).
7. **Why does `TemperatureScaler` enforce `T >= 1.0` in serving?**  
   *Answer*: On small validation splits (`n = 28`), unconstrained L-BFGS can learn `T < 1.0`, sharpening logits and increasing overconfidence on unseen queries (`nic/serving/adapter.py:74`).
8. **How does `ConstrainedLinUCB` balance exploration with safety?**  
   *Answer*: `allowed_arms()` (`nic/bandits/contextual_bandit.py:39`) enforces hard policy constraints first (forbidding `fast` on `high` complexity and `none` search when `requires_search=True`) before computing UCB scores $\hat{\theta}_a^\top x + \alpha\sqrt{x^\top A_a^{-1}x}$.
9. **What happens when an external LLM fails or rate-limits?**  
   *Answer*: `core/llm.py` retries only transient errors (`429`, `500–504`, `timeout`) and falls back down the tier chain. In v2, `ModelGateway` (`core/model_gateway.py`) uses `CircuitBreaker` (`failure_threshold=3`), AIMD `AdaptiveResourceManager`, and OpenRouter → Gemini fallback.
10. **Why is NIC 2.0 still in `shadow` mode, and what is required for `assisted` mode?**  
    *Answer*: Currently only `3` genuine `routing_outcomes.jsonl` rows and `24` genuine `nic_shadow.jsonl` rows exist (`< 50` minimum threshold). We must accumulate `>= 50` complete live outcomes verifying agent/tier/search agreement and calibrated latency/token MAE before enabling `assisted` mode.
