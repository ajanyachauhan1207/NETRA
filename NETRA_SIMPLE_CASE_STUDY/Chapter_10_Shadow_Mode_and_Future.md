# Chapter 10: Shadow Mode and Future Development

## What is Shadow Mode?

### 1. What is it?
In **Shadow Mode**, NIC 2.0 runs on real user prompts and writes down what it *would* choose (`logs/nic_shadow.jsonl`), but NETRA's existing system still makes the actual decision.

### 2. Why does NETRA need it?
A model that gets `89%` on a small test file (`47` prompts) might still make silly mistakes on messy real-world prompts. Turning on autonomous control too early could send coding tasks to the wrong agent or waste tokens.

### 3. How does it work?
- `NICConfig.deployment_mode` defaults to `"shadow"` in [nic/config/settings.py](file:///d:/netra/nic/config/settings.py).
- In `core/orchestrator.py` and `core/search_engine.py`, `nic_recommend()` runs and logs 15 telemetry fields, while `shadow` mode explicitly skips applying `nic_agent_override` or `model_tier`.
- **Assisted Mode** (not yet active): Lets NIC pick `model_tier` (when confidence is medium/high and not OOD) and `agent` (when confidence is high and not OOD).
- **Active Mode** (not yet active): Lets NIC + `ConstrainedLinUCB` bandit make live routing decisions within policy limits.

### 4. Real-world example
A trainee pilot sitting in the co-pilot seat: they call out every turn and landing speed (*Shadow Mode*), while the captain still holds the controls until the trainee passes **50+ real flights** safely.

### 5. Where is it in my code?
- Mode config: [nic/config/settings.py](file:///d:/netra/nic/config/settings.py)
- Mode gating: [core/orchestrator.py:203-211](file:///d:/netra/core/orchestrator.py#L203-L211)
- Phase 1 Shadow Report: [reports/nic2_phase1_shadow_validation.md](file:///d:/netra/reports/nic2_phase1_shadow_validation.md)

### 6. What should I remember?
- **Current verdict**: **NOT READY for Assisted Mode** (`3` genuine `routing_outcomes.jsonl` rows and `24` genuine `nic_shadow.jsonl` rows — we need **≥ 50** genuine outcomes first).
- **Future improvements**:
  1. Collect ≥ 50 live prompts in Shadow Mode and evaluate agreement & latency/token MAE.
  2. Wire `/v2/orchestrate` and `/rag/*` into the React UI.
  3. Clean up duplicate definitions in `agents/eval_agent.py`.
  4. Add a `/mithi/chat` Gemini endpoint for MITHI's conversational personality.
