"""Research agent: searches, reads sources, cites URLs."""

from core.agent import BaseAgent
from core.models import TaskState
from core.tools import fetch_page, web_search


class ResearchAgent(BaseAgent):
    name = "research"
    system_prompt = (
        "You are NETRA Research. Always run at least 2 web searches. "
        "Read key pages with fetch_page. Cross-check claims. "
        "Write a structured report with key findings, open questions, "
        "and a Sources list of real URLs. Never invent sources."
    )


_agent = ResearchAgent(tools=[web_search, fetch_page])


def run(state: TaskState) -> dict[str, str]:
    result = _agent.run(state.task)
    for s in result.steps:
        print(f"[{s.kind}] {s.name}: {s.data[:100]}")
    return {"agent": "research", "result": result.answer}