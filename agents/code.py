"""Code agent: writes, runs, debugs code in a workspace folder."""

from core.agent import BaseAgent
from core.models import TaskState
from core.tools import list_files, read_file, run_python, write_file


class CodeAgent(BaseAgent):
    name = "code"
    max_steps = 12
    system_prompt = (
        "You are NETRA Code, a senior software engineer. "
        "Write code with write_file, execute it with run_python, "
        "read errors, fix them, and rerun until it works. "
        "Never claim success without a passing run. "
        "Finish with: files created, how to run, and test output."
    )


_agent = CodeAgent(tools=[write_file, read_file, list_files, run_python])


def run(state: TaskState) -> dict:
    result = _agent.run(state.task, require_approval=state.require_approval)
    for s in result.steps:
        print(f"[{s.kind}] {s.name}: {s.data[:100]}")
    return {
        "agent": "code",
        "result": result.answer,
        "status": result.status,
        "approval_id": result.approval_id,
    }