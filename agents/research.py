"""Dummy research agent. Returns a placeholder finding."""

from core.models import TaskState


def run(state: TaskState) -> dict[str, str]:
    """Record that research handled this task."""
    return {
        "agent": "research",
        "result": f"[research] Notes on: {state.task}",
    }
