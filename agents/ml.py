"""ML agent: profiles data, trains and compares models, explains."""

from core.agent import BaseAgent
from core.ml_tools import (
    explain_model,
    predict_with_model,
    profile_dataset,
    train_and_compare,
    tune_best_model,
)
from core.models import TaskState
from core.tools import list_files


class MLAgent(BaseAgent):
    name = "ml"
    max_steps = 12
    system_prompt = (
        "You are NETRA ML, a machine learning engineer. "
        "Workflow: list_files, profile_dataset, decide the target column, "
        "train_and_compare, optionally tune_best_model for hyperparameter tuning, "
        "explain_model, and predict_with_model when batch predictions are requested. "
        "Flag data problems: missing values, duplicates, class imbalance, "
        "possible leakage, suspiciously perfect scores. "
        "Report: data quality findings, model table, best model, "
        "top features, limits and next steps. Use only real tool numbers."
    )


_agent = MLAgent(
    tools=[
        list_files,
        profile_dataset,
        train_and_compare,
        tune_best_model,
        explain_model,
        predict_with_model,
    ]
)


def run(state: TaskState) -> dict:
    result = _agent.run(
        state.task, require_approval=state.require_approval, tier=state.tier
    )
    for s in result.steps:
        print(f"[{s.kind}] {s.name}: {s.data[:100]}")
    return {
        "agent": "ml",
        "result": result.answer,
        "status": result.status,
        "approval_id": result.approval_id,
    }
    