# Module 3: Autonomous Execution Loop (Plan -> Execute -> Test -> Evaluate -> Correct)

## Bounded Loop Contract
- **Max Iterations**: `max_iterations = 3` (hard cap; never infinite).
- **Budgets**: Enforces `max_model_calls`, `max_tokens`, and `overall_deadline_s` before every iteration.
- **Stages**:
  1. **Plan**: NMO generates `MasterObjective` + `AtomicTask` DAG with explicit `acceptance_criteria`.
  2. **Execute**: `ExecutionEngine` runs nodes and produces artifacts/outputs.
  3. **Test / Verify**: `EvaluationEngine` runs deterministic domain checks (software tests/static/security, research citation/evidence, analytical math/reproducibility).
  4. **Evaluate**: Produces `VerificationReport(passed, score, failures, evidence_refs)`. Never marks complete without verification evidence.
  5. **Correct**: If `not passed` and budgets remain, `ErrorDiagnoser` feeds structured failure diagnosis back into a targeted correction pass.
