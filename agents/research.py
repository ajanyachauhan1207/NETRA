"""Research agent. Uses Gemini to produce research notes."""

from core.llm import ask
from core.models import TaskState

PROMPT = (
    "You are NETRA Research, a research assistant. "
    "Give a clear, structured summary with key points "
    "and open questions.\n\nTopic: {task}"
)


def run(state: TaskState) -> dict[str, str]:
    """Run research on the task using Gemini."""
    return {
        "agent": "research",
        "result": ask(PROMPT.format(task=state.task)),
    }