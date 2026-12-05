"""Pydantic models shared by the orchestrator and the API."""

from typing import Literal

from pydantic import BaseModel, Field

# Agents wired into the skeleton. Core is meant to grow to eight.
AgentName = Literal["research", "code", "ml", "security"]


class TaskRequest(BaseModel):
    """Body of POST /task."""

    task: str = Field(..., min_length=1, description="What NETRA should do.")


class TaskState(BaseModel):
    """State passed through the LangGraph orchestrator."""

    task: str
    agent: AgentName | None = None
    result: str = ""


class TaskResponse(BaseModel):
    """Result returned by POST /task."""

    task: str
    agent: AgentName
    result: str
