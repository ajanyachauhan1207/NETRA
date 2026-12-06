"""Deterministic tests for core data contracts and planner structured outputs."""

from types import SimpleNamespace
from unittest.mock import patch

from core import planner
from core.agent import AgentResult, Step
from core.models import (
    ArtifactReference,
    EvaluationReport,
    PlanResponse,
    StructuredAgentResult,
    Subtask,
    TaskPlan,
    ToolCallRecord,
)


def main() -> None:
    results: list[tuple[str, bool]] = []

    tp = TaskPlan(
        task="build api",
        subtasks=[Subtask(step=1, agent="code", instruction="write app.py")],
    )
    results.append(("TaskPlan has plan_id and timestamp", bool(tp.plan_id and tp.created_at)))

    er = EvaluationReport(task="t", agent="research", judge_score=5, passed=True)
    results.append(("EvaluationReport has report_id", bool(er.report_id)))

    fake_steps = [
        Step("tool_call", "clean_dataset", "{'path': 'a.csv'}"),
        Step("tool_result", "clean_dataset", '{"output_file": "a_cleaned.csv", "rows": 10}'),
        Step("final", "data", "Cleaned 10 rows."),
    ]
    artifacts = planner._extract_artifacts(fake_steps)
    calls = planner._extract_tool_calls(fake_steps)
    results.append(("extracts ArtifactReference", len(artifacts) == 1 and artifacts[0].path == "a_cleaned.csv"))
    results.append(("extracts ToolCallRecord", len(calls) == 1 and calls[0].name == "clean_dataset" and not calls[0].is_error))

    fake_res = AgentResult(answer="Cleaned 10 rows.", steps=fake_steps, seconds=0.4, tokens=42)
    fake_mod = SimpleNamespace(
        run=lambda state: {"agent": "data", "result": "Cleaned 10 rows."},
        _agent=SimpleNamespace(last_result=fake_res),
    )
    with patch.dict(planner.AGENTS, {"data": fake_mod}), patch.object(
        planner, "make_plan", return_value=[{"agent": "data", "instruction": "clean a.csv"}]
    ), patch.object(planner.memory, "add"):
        out = planner.run_plan("clean a.csv")

    validated = PlanResponse.model_validate(out)
    results.append(("run_plan returns valid PlanResponse", validated.all_ok is True))
    results.append(("structured_steps populated", len(validated.structured_steps) == 1))
    s0 = validated.structured_steps[0]
    results.append(("structured step has artifact", s0.artifacts[0].path == "a_cleaned.csv"))
    results.append(("structured step has tokens", s0.tokens == 42))

    # Parallel stage execution + artifact handoff to downstream stage
    stages = planner._group_stages([
        {"agent": "research", "instruction": "r", "parallel_group": 1},
        {"agent": "data", "instruction": "d", "parallel_group": 1},
        {"agent": "ml", "instruction": "m", "parallel_group": 2},
    ])
    results.append(("groups parallel_group=1 together", len(stages) == 2 and len(stages[0]) == 2))

    seen_ml_inst = []
    res_data = AgentResult(
        answer="Cleaned.",
        steps=[Step("tool_result", "clean_dataset", '{"output_file": "d_clean.csv"}')],
        seconds=0.1,
        tokens=5,
    )
    res_res = AgentResult(
        answer="Researched.",
        steps=[Step("tool_result", "web_search", "info")],
        seconds=0.1,
        tokens=5,
    )
    res_ml = AgentResult(
        answer="Trained.",
        steps=[Step("tool_result", "train_and_compare", "0.95")],
        seconds=0.1,
        tokens=5,
    )
    m_res = SimpleNamespace(run=lambda s: {"agent": "research", "result": "Researched."}, _agent=SimpleNamespace(last_result=res_res))
    m_data = SimpleNamespace(run=lambda s: {"agent": "data", "result": "Cleaned."}, _agent=SimpleNamespace(last_result=res_data))

    def ml_run(s):
        seen_ml_inst.append(s.task)
        return {"agent": "ml", "result": "Trained."}

    m_ml = SimpleNamespace(run=ml_run, _agent=SimpleNamespace(last_result=res_ml))
    with patch.dict(planner.AGENTS, {"research": m_res, "data": m_data, "ml": m_ml}), patch.object(
        planner,
        "make_plan",
        return_value=[
            {"agent": "research", "instruction": "r", "parallel_group": 1},
            {"agent": "data", "instruction": "d", "parallel_group": 1},
            {"agent": "ml", "instruction": "m", "parallel_group": 2},
        ],
    ), patch.object(planner, "ask", return_value="Final merged."), patch.object(
        planner, "_judge_claims", return_value=[]
    ), patch.object(
        planner.memory, "add"
    ), patch.object(planner.knowledge_graph, "add_edge"):
        p_out = planner.run_plan("full pipeline")
    results.append(("parallel plan runs all 3 steps", len(p_out["steps"]) == 3 and p_out["all_ok"]))
    results.append(("passes artifacts to downstream stage", "d_clean.csv" in seen_ml_inst[0]))

    with patch.object(planner, "_judge", return_value={"judge_score": 2, "unsupported_claims": ["fake claim"]}):
        j_probs = planner._judge_claims("answer", "evidence")
    results.append(("judge_claims flags low-score claims", len(j_probs) == 1))

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")


if __name__ == "__main__":
    main()
