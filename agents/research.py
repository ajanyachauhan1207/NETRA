"""Research agent: searches, reads sources, cites URLs."""

from core.agent import BaseAgent
from core.memory import recall
from core.models import TaskState
from core.tools import fetch_page, search_arxiv, web_search


class ResearchAgent(BaseAgent):
    name = "research"
    system_prompt = (
        "You are NETRA Research. Call recall once first. Memory results are "
        "leads, not proof: label them [memory], never cite them as web "
        "sources. Run at least 2 web searches (or search_arxiv for academic "
        "topics), then read the "
        "2 best pages with fetch_page. Cross-check claims across sources. "
        "State only facts found in tool output. Anything from your own "
        "background knowledge goes under a heading 'Unverified background', "
        "kept short. End with a Sources list of real URLs from the tools. "
        "Never invent sources or numbers."
    )


_agent = ResearchAgent(tools=[web_search, search_arxiv, fetch_page, recall])


def run(state: TaskState) -> dict[str, str]:
    result = _agent.run(state.task, require_approval=state.require_approval, tier=state.tier)
    for s in result.steps:
        print(f"[{s.kind}] {s.name}: {s.data[:100]}")
    return {"agent": "research", "result": result.answer}