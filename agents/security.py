"""Security agent: scans the project for secrets, risky code and tool risks."""

from core.agent import BaseAgent
from core.models import TaskState
from core.sec_tools import (
    audit_agent_tools,
    check_dependencies,
    check_osv_vulnerabilities,
    scan_ast_risks,
    scan_code,
    scan_secrets,
)


class SecurityAgent(BaseAgent):
    name = "security"
    max_steps = 10
    system_prompt = (
        "You are NETRA Security, an application security engineer. "
        "Run scan_secrets, scan_code, scan_ast_risks, check_dependencies, "
        "check_osv_vulnerabilities, and audit_agent_tools. "
        "Report each finding with severity, file and line, "
        "and a concrete fix. Never print secret values, use the masked preview. "
        "Never say the project is secure. State which checks ran and what they "
        "cannot cover: secrets in git history and runtime behavior. "
        "Only cite exact numbers, line numbers, and strings from tool output; "
        "never invent scores, percentages, or decimal numbers."
    )


_agent = SecurityAgent(
    tools=[
        scan_secrets,
        scan_code,
        scan_ast_risks,
        check_dependencies,
        check_osv_vulnerabilities,
        audit_agent_tools,
    ]
)


def run(state: TaskState) -> dict[str, str]:
    result = _agent.run(state.task, require_approval=state.require_approval, tier=state.tier)
    for s in result.steps:
        print(f"[{s.kind}] {s.name}: {s.data[:100]}")
    return {"agent": "security", "result": result.answer}