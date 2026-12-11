# NETRA — NIC 2.0 Phase 1: Live Shadow Validation Report

- **Deployment Mode**: `shadow` (preserved; Assisted/Active modes NOT activated)
- **Validation Verdict**: **INSUFFICIENT DATA** (`3` genuine entries in `logs/routing_outcomes.jsonl`, `24` genuine non-test entries in `logs/nic_shadow.jsonl`; minimum `50` required)
- **Assisted Mode Readiness**: **NOT READY** (awaiting ≥50 complete genuine routing outcomes post-instrumentation)

---

## 1. Files Inspected and Modified

### Inspected
- Telemetry & Logs: `logs/nic_shadow.jsonl` (35 rows), `logs/routing_outcomes.jsonl` (3 rows), `logs/runs.jsonl` (69 rows), `datasets/evaluation/nic2_shadow_validation.json`
- Core & Routing: [core/trace.py](file:///d:/netra/core/trace.py), [core/router_outcomes.py](file:///d:/netra/core/router_outcomes.py), [core/neural_router.py](file:///d:/netra/core/neural_router.py), [core/orchestrator.py](file:///d:/netra/core/orchestrator.py), [core/search_engine.py](file:///d:/netra/core/search_engine.py), [core/policies.py](file:///d:/netra/core/policies.py), [core/models.py](file:///d:/netra/core/models.py), [core/agent.py](file:///d:/netra/core/agent.py), [core/planner.py](file:///d:/netra/core/planner.py)
- NIC 2.0: [nic/serving/adapter.py](file:///d:/netra/nic/serving/adapter.py), [nic/telemetry/schema.py](file:///d:/netra/nic/telemetry/schema.py), [nic/decision/schemas.py](file:///d:/netra/nic/decision/schemas.py), [nic/config/settings.py](file:///d:/netra/nic/config/settings.py), [nic/confidence/calibration.py](file:///d:/netra/nic/confidence/calibration.py)

### Modified (Telemetry Completeness Only — No Routing/Model/RBAC Changes)
1. [nic/decision/schemas.py](file:///d:/netra/nic/decision/schemas.py) — Added optional `request_id` to `NICRequest` and `NICRecommendation`.
2. [nic/telemetry/schema.py](file:///d:/netra/nic/telemetry/schema.py) — Extended `NICShadowRecord` with `request_id`, `predicted_agent`, `actual_selected_agent`, `actual_model_tier`, `actual_search_strategy`, `agreed_search`, `confidence_band`, `is_ood`, `predicted_latency_ms`, `actual_latency_ms`, `predicted_tokens`, `actual_tokens`, `fallback_status`, and `deployment_mode`.
3. [nic/serving/adapter.py](file:///d:/netra/nic/serving/adapter.py) — Populated all 15 Task 2 telemetry fields on `NICShadowRecord` (preserving `actual_latency_ms`, `actual_tokens`, and `actual_search_strategy` as `null` at `recommend()` time).
4. [core/router_outcomes.py](file:///d:/netra/core/router_outcomes.py) — Extended `record_outcome()` to accept `request_id`, `predicted_*`, `actual_search_strategy`, `confidence_band`, `is_ood`, `fallback_status`, and `tokens: int | None = None` (preserving unavailable token counts as `null`).
5. [core/orchestrator.py](file:///d:/netra/core/orchestrator.py) — Forwarded `nic_rec` prediction metadata and `request_id` into `record_outcome()`.
6. [core/search_engine.py](file:///d:/netra/core/search_engine.py) — Added `_resolve_search_with_nic()` so `run_search()` and `stream_search()` invoke `nic_recommend()` once per request and log complete outcomes via `record_outcome()`.
7. `reports/nic2_phase1_shadow_validation.json` & `reports/nic2_phase1_shadow_validation.md` — Generated this report.

---

## 2. Root Cause: Why Live Routing Outcomes Were Near Zero

1. `record_outcome()` was only called in `core/orchestrator.py` (`run_task()`), never in `core/search_engine.py` (`/search` and `/search/stream`, which is the default UI mode) or `core/planner.py`. Consequently, search queries wrote to `logs/nic_shadow.jsonl` without ever writing to `logs/routing_outcomes.jsonl`.
2. `NICShadowRecord` omitted `request_id`, `is_ood`, `confidence_band`, `predicted_latency_ms`, `predicted_tokens`, `actual_latency_ms`, `actual_tokens`, `actual_search_strategy`, and `fallback_status`.
3. `core/orchestrator.py` did not pass `tokens` to `record_outcome()`, causing all 3 existing outcomes to record `tokens: 0` even when `logs/runs.jsonl` recorded `4411` tokens.

**Verification after fix**: In an isolated `TemporaryDirectory` smoke test, `NICServingAdapter.recommend()` produced zero missing keys across all 15 Task 2 fields (`TEMP_SHADOW_KEYS_MISSING: []`), preserving unavailable runtime fields as `null`.

---

## 3. Genuine Outcome Count

- `logs/routing_outcomes.jsonl`: **3** genuine entries (`hi`, `t`, and `scan the repository...`).
- `logs/nic_shadow.jsonl`: **35** total entries, of which **11** (`ts` `1796644701.8`–`1796644702.3`) came from the synthetic Phase 8 test script and **24** are genuine/live entries.
- **Threshold check**: `3 < 50` outcomes and `24 < 50` shadow entries → **INSUFFICIENT DATA**.

---

## 4. Agreement Metrics (Observed Pre-Fix Shadow Logs)

| Metric | Genuine Shadow (`n = 24`) | All Shadow (`n = 35`) |
|---|---|---|
| Agent agreement | **0.7083** (17/24; 95% Wilson CI: `[0.5083, 0.8509]`) | **0.7429** (26/35) |
| Model-tier agreement | **0.8333** (20/24; 95% Wilson CI: `[0.6415, 0.9332]`) | **0.7714** (27/35) |
| Search-strategy agreement | `null` (not logged pre-fix) | `null` |
| Avg routing latency (ms) | `8125.29` (skewed by cold-start 11s–57s spikes) | `5909.04` |
| Confidence (min / median / max) | `0.2611` / `0.8421` / `0.9933` | `0.2611` / `0.8421` / `0.9975` |
| Confidence bands (`<0.45` / `0.45–0.70` / `≥0.70`) | `4` / `3` / `17` | `5` / `3` / `27` |

---

## 5. Latency and Token Calibration

- **Latency prediction MAE**: `null` (insufficient paired `predicted_latency_ms` vs `total_latency_ms` outcomes; historical shadow logs omitted `predicted_latency_ms` and `request_id`).
- **Token prediction MAE**: `null` (historical outcomes lacked `predicted_tokens` and recorded `tokens: 0`).
- **Fallback frequency**: `null` (historical logs lacked `fallback_status`).

---

## 6. OOD & Safety Verification

- **`deployment_mode`**: Verified `"shadow"` (`NICConfig.deployment_mode == "shadow"`).
- **No shadow override**: Confirmed in `core/orchestrator.py` and `core/search_engine.py` that `shadow` mode never alters `chosen_tier`, `nic_agent_override`, or `effective_mode`.
- **OOD safe fallback**:
  - Gibberish prompt (`"zxqjvplk blorbify quantum waffle 99812"`): `is_ood = True`, `confidence_band = "low"`, `fallback = "llm_fast_router"` (correctly overriding raw softmax `0.9352`).
  - Ambiguous prompt (`"help me with this"`): `is_ood = True`, `confidence_band = "low"`, `fallback = "llm_fast_router"`.
- **Approval gates**: `requires_approval("write_file") == True` and `requires_approval("run_python") == True` remain enforced.

---

## 7. Identified Issues

1. **Insufficient Genuine Sample Size**: Only `3` outcomes and `24` genuine shadow entries exist (`< 50`).
2. **Cold-Start Latency Spikes**: Initial MiniLM/PyTorch loading caused `11s–57s` `routing_latency_ms` on early requests.
3. **Unauthenticated Local Dev RBAC**: When `NETRA_API_KEY` and `NETRA_RBAC_KEYS` are unset, `core/rbac.py` defaults to `("local", "admin")`, allowing `POST /nic/mode` without a key in local dev; production must set RBAC keys.

---

## 8. Assisted Mode Readiness Verdict

**INSUFFICIENT DATA — NOT READY FOR ASSISTED MODE.**  
Telemetry completeness is now fixed in `shadow` mode. Next step: accumulate **≥50 genuine production routing outcomes** under `deployment_mode = "shadow"` and re-run Phase 1 evaluation before requesting approval for Assisted Mode.
