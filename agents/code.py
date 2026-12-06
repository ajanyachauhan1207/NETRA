"""Code agent: writes, runs, debugs code in a workspace folder."""

from core.agent import BaseAgent
from core.models import TaskState
from core.tools import (
    edit_workspace_file,
    list_files,
    read_file,
    run_python,
    search_workspace,
    write_file,
)


class CodeAgent(BaseAgent):
    name = "code"
    max_steps = 14
    system_prompt = (
        "You are NETRA Code, a senior software engineer. "
        "Use search_workspace and read_file to inspect existing code, "
        "write_file or edit_workspace_file to make targeted changes, "
        "and run_python to execute code and tests until everything passes. "
        "Never claim success without a passing run. "
        "Finish with: files created/edited, how to run, and test output."
    )


_agent = CodeAgent(
    tools=[
        write_file,
        edit_workspace_file,
        read_file,
        search_workspace,
        list_files,
        run_python,
    ]
)


def run(state: TaskState) -> dict:
    result = _agent.run(
        state.task, require_approval=state.require_approval, tier=state.tier
    )
    for s in result.steps:
        print(f"[{s.kind}] {s.name}: {s.data[:100]}")
    return {
        "agent": "code",
        "result": result.answer,
        "status": result.status,
        "approval_id": result.approval_id,
    }