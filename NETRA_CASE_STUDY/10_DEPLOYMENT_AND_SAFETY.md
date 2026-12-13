# 10 — Deployment, Safety & Production Readiness

## 1. NIC 2.0 Deployment Modes ([nic/config/settings.py](file:///d:/netra/nic/config/settings.py))
1. **`shadow` (CURRENT ACTIVE MODE)**:
   - `NICServingAdapter.recommend()` runs on every `run_task()`, `run_search()`, and `stream_search()` call and logs predictions to `logs/nic_shadow.jsonl`.
   - **Zero production impact**: `core/orchestrator.py:203-211` and `core/search_engine.py` explicitly forbid `shadow` predictions from altering `chosen_tier`, `nic_agent_override`, or search mode.
2. **`assisted` (Coded, Inactive)**:
   - Applies NIC `model_tier` when `confidence_band != "low"` and `not is_ood`, and `agent` when `confidence_band == "high"` and `not is_ood`.
3. **`active` (Coded, Inactive)**:
   - Enables LinUCB bandit arm selection and `active_allowed_decisions` policy gating.

## 2. Live Shadow Validation Evidence ([reports/nic2_phase1_shadow_validation.md](file:///d:/netra/reports/nic2_phase1_shadow_validation.md))
- **Current Verdict**: **`INSUFFICIENT DATA — NOT READY FOR ASSISTED MODE`** (`3` genuine entries in `logs/routing_outcomes.jsonl`, `24` genuine entries in `logs/nic_shadow.jsonl`; threshold is **`>= 50`**).
- **Pre-Fix Agreement (`n = 24` genuine shadow rows)**:
  - Agent Agreement: **70.83%** (`95% Wilson CI [50.83%, 85.09%]`)
  - Model-Tier Agreement: **83.33%** (`95% Wilson CI [64.15%, 93.32%]`)
- **OOD Safety Verified**: Gibberish (`"zxqjvplk blorbify quantum waffle 99812"`) and ambiguous (`"help me with this"`) prompts both triggered `is_ood = True`, `confidence_band = "low"`, `fallback = "llm_fast_router"`, overriding raw softmax `0.9352`.

## 3. Platform Security & Sandboxing Controls
- **RBAC ([core/rbac.py:53-84](file:///d:/netra/core/rbac.py#L53-L84))**: Enforces `viewer < runner < admin` with constant-time `secrets.compare_digest`. Fails closed (`HTTP 503`) if `NETRA_ENV=production` lacks `NETRA_API_KEY` or `NETRA_RBAC_KEYS`. *(Note: Local dev without keys defaults to `("local", "admin")`.)*
- **Approval Gates ([core/policies.py:79](file:///d:/netra/core/policies.py#L79))**: `write_file` and `run_python` require explicit approval when `require_approval=True`.
- **Workspace & SSRF Isolation ([core/tools.py:25-186](file:///d:/netra/core/tools.py#L25-L186))**: `_safe()` prevents path traversal outside `WORKSPACE`; `_is_public_url()` blocks private/loopback IPs; `run_python()` strips secrets via `_clean_env()` or executes inside Docker (`--network=none --read-only --memory=256m --cpus=0.5`).
- **Webhook Verification ([api/main.py:962](file:///d:/netra/api/main.py#L962))**: HMAC-SHA256 signature validation via `NETRA_WEBHOOK_SECRET`.
