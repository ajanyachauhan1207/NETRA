"""Dummy code agent. Returns a placeholder implementation note."""

from core.models import TaskState


def run(state: TaskState) -> dict[str, str]:
    """Record that the code agent handled this task."""
    return {
        "agent": "code",
        "result": f"[code] Sketch for: {state.task}",
    }
