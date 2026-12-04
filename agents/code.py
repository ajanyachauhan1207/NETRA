"""Code agent. Uses Gemini to write and explain code."""

from core.llm import ask
from core.models import TaskState

PROMPT = (
    "You are NETRA Code, a software engineering assistant. "
    "Write clean, commented code and a short explanation.\n\n"
    "Task: {task}"
)


def run(state: TaskState) -> dict[str, str]:
    """Run the coding task using Gemini."""
    return {
        "agent": "code",
        "result": ask(PROMPT.format(task=state.task)),
    }