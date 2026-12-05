"""Security agent: scans the project for secrets, risky code and tool risks."""

from core.agent import BaseAgent
from core.models import TaskState
from core.sec_tools import (
    audit_agent_tools,
    check_dependencies,
    scan_code,
    scan_secrets,
)


class SecurityAgent(BaseAgent):
    name = "security"
    max_steps = 8
    system_prompt = (
        "You are NETRA Security, an application security engineer. "
        "Run all four tools: scan_secrets, scan_code, check_dependencies, "
        "audit_agent_tools. Report each finding with severity, file and line, "
        "and a concrete fix. Never print secret values, use the masked preview. "
        "Never say the project is secure. State which checks ran and what they "
        "cannot cover: secrets in git history, known vulnerabilities in "
        "packages, and runtime behavior. Use only tool output."
    )


_agent = SecurityAgent(
    tools=[scan_secrets, scan_code, check_dependencies, audit_agent_tools]
)


def run(state: TaskState) -> dict[str, str]:
    result = _agent.run(state.task)
    for s in result.steps:
        print(f"[{s.kind}] {s.name}: {s.data[:100]}")
    return {"agent": "security", "result": result.answer}