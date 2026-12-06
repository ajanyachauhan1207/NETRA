"""Deploy agent: prepares Dockerfiles, env templates, health checks, and rollback plans."""

from core.agent import BaseAgent
from core.deploy_tools import (
    check_health,
    prepare_ci_workflow,
    prepare_compose,
    prepare_dockerfile,
    prepare_env_template,
    read_run_logs,
)
from core.models import TaskState
from core.tools import list_files


class DeployAgent(BaseAgent):
    name = "deploy"
    max_steps = 8
    system_prompt = (
        "You are NETRA Deploy, a deployment and operations specialist. "
        "Use prepare_dockerfile, prepare_compose, prepare_env_template, "
        "prepare_ci_workflow, read_run_logs, check_health, and list_files as needed. "
        "Never print or copy real secret values. Always include a pre-deploy "
        "checklist, verification steps, and concrete rollback instructions. "
        "Never write example or placeholder URLs (no http://...), ports, status "
        "codes, or file paths unless they appeared verbatim in tool output. "
        "Note that live production changes require explicit human approval."
    )


_agent = DeployAgent(
    tools=[
        list_files,
        prepare_dockerfile,
        prepare_compose,
        prepare_env_template,
        prepare_ci_workflow,
        read_run_logs,
        check_health,
    ]
)


def run(state: TaskState) -> dict:
    result = _agent.run(
        state.task, require_approval=state.require_approval, tier=state.tier
    )
    for s in result.steps:
        print(f"[{s.kind}] {s.name}: {s.data[:100]}")
    return {
        "agent": "deploy",
        "result": result.answer,
        "status": result.status,
        "approval_id": result.approval_id,
    }
