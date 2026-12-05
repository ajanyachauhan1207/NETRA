"""Deterministic tests for platform policies and human approval checkpoints."""

import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException

from api import main as api_main
from api.main import create_task, get_approvals, resolve_approval
from core import agent as agent_mod
from core import policies
from core.models import ApprovalDecision, TaskRequest, TaskResponse
from core.policies import (
    clear_approvals,
    create_approval,
    decide_approval,
    get_approval,
    list_approvals,
    requires_approval,
)


def _fake_call_resp(name: str, args: dict):
    call = SimpleNamespace(name=name, args=args)
    cand = SimpleNamespace(content=SimpleNamespace(role="model", parts=[]))
    return SimpleNamespace(
        function_calls=[call],
        candidates=[cand],
        text="",
        usage_metadata=SimpleNamespace(total_token_count=10),
    )


def _fake_text_resp(text: str):
    return SimpleNamespace(
        function_calls=[],
        candidates=[],
        text=text,
        usage_metadata=SimpleNamespace(total_token_count=5),
    )


def main() -> None:
    results: list[tuple[str, bool]] = []
    orig_db = policies.DB_PATH
    with tempfile.TemporaryDirectory() as tmp:
        policies.DB_PATH = Path(tmp) / "test.db"
        clear_approvals()
        try:
            _run_checks(results)
        finally:
            policies.DB_PATH = orig_db

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


def _run_checks(results: list[tuple[str, bool]]) -> None:

    results.append(("sensitive tool flagged", requires_approval("write_file") is True))
    results.append(("read-only tool allowed", requires_approval("list_files") is False))

    rec = create_approval("code", "write_file", {"path": "a.py"}, "write a.py")
    results.append(("approval starts pending", rec.status == "pending"))
    results.append(("list pending finds it", len(list_approvals("pending")) == 1))
    decide_approval(rec.approval_id, True, "looks good")
    results.append(("decide updates status", get_approval(rec.approval_id).status == "approved"))

    # Agent pauses on sensitive tool when require_approval=True
    executed = []

    def write_file(path: str) -> str:
        executed.append(path)
        return "written"

    def list_files() -> str:
        return "[]"

    ag = agent_mod.BaseAgent(tools=[write_file, list_files])
    with patch.object(
        agent_mod, "generate", return_value=_fake_call_resp("write_file", {"path": "x.py"})
    ), patch.object(agent_mod, "log_run"):
        res = ag.run("create x.py", require_approval=True)
    results.append(("agent pauses for approval", res.status == "awaiting_approval"))
    results.append(("approval_id returned", bool(res.approval_id)))
    results.append(("sensitive tool not executed", executed == []))

    # Agent allows read-only tool even when require_approval=True
    with patch.object(
        agent_mod,
        "generate",
        side_effect=[_fake_call_resp("list_files", {}), _fake_text_resp("done")],
    ), patch.object(agent_mod, "log_run"):
        res_ro = ag.run("list", require_approval=True)
    results.append(("read-only tool completes", res_ro.status == "completed" and res_ro.answer == "done"))

    # Agent respects approval_callback denial
    with patch.object(
        agent_mod,
        "generate",
        side_effect=[
            _fake_call_resp("write_file", {"path": "y.py"}),
            _fake_text_resp("aborted"),
        ],
    ), patch.object(agent_mod, "log_run"):
        res_cb = ag.run("create y.py", approval_callback=lambda t, a, r: False)
    results.append(("callback denial blocks execution", executed == [] and res_cb.tool_errors == 1))

    # API endpoints work and 404 on unknown ID
    pending = get_approvals("pending")
    results.append(("GET /approvals returns pending", len(pending) >= 1))
    resolved = resolve_approval(pending[0].approval_id, ApprovalDecision(approved=False, note="no"))
    results.append(("POST /approvals denies", resolved.status == "denied"))
    try:
        resolve_approval("nonexistent", ApprovalDecision(approved=True))
        results.append(("unknown approval raises 404", False))
    except HTTPException as e:
        results.append(("unknown approval raises 404", e.status_code == 404))

    # Auto-gating via predict_risk when require_approval=None
    seen_req = []

    def fake_run_task(task: str, require_approval: bool = False) -> TaskResponse:
        seen_req.append(require_approval)
        return TaskResponse(task=task, agent="deploy", result="ok")

    with patch.object(api_main, "predict_risk", return_value={"sensitive": True, "confidence": 0.9}), patch.object(
        api_main, "run_task", side_effect=fake_run_task
    ):
        create_task(TaskRequest(task="prepare a Dockerfile"))
    results.append(("auto-gating sets require_approval=True on risky task", seen_req == [True]))


if __name__ == "__main__":
    main()
