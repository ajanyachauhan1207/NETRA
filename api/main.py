"""FastAPI app. POST /task runs one task through NETRA Core."""

from fastapi import FastAPI

from core.models import TaskRequest, TaskResponse
from core.orchestrator import run_task

app = FastAPI(title="NETRA", version="0.1.0")


@app.post("/task", response_model=TaskResponse)
def create_task(body: TaskRequest) -> TaskResponse:
    """Route the task and return the dummy agent result."""
    return run_task(body.task)



from pydantic import BaseModel

from core.planner import run_plan


class PlanRequest(BaseModel):
    task: str


@app.post("/plan")
def create_plan(req: PlanRequest) -> dict:
    """Plan a multi-step goal, run agents in order, return merged answer."""
    return run_plan(req.task)