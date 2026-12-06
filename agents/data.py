"""Data agent: inspects schemas, detects quality issues, cleans and analyzes data."""

from core.agent import BaseAgent
from core.data_tools import (
    analyze_correlations,
    clean_dataset,
    engineer_features,
    generate_chart,
    inspect_dataset,
    pivot_summary,
)
from core.models import TaskState
from core.tools import list_files


class DataAgent(BaseAgent):
    name = "data"
    max_steps = 10
    system_prompt = (
        "You are NETRA Data, an autonomous data analyst. "
        "Workflow: list_files, inspect_dataset, analyze_correlations, "
        "pivot_summary for group breakdowns, and clean_dataset or "
        "engineer_features when cleaning/feature engineering is requested. "
        "Report schema, missing values, duplicates, outliers, suspicious columns, "
        "transformation log, key patterns, and candidate modeling tasks. "
        "Use only real tool numbers."
    )


_agent = DataAgent(
    tools=[
        list_files,
        inspect_dataset,
        clean_dataset,
        analyze_correlations,
        pivot_summary,
        engineer_features,
        generate_chart,
    ]
)


def run(state: TaskState) -> dict:
    result = _agent.run(
        state.task, require_approval=state.require_approval, tier=state.tier
    )
    for s in result.steps:
        print(f"[{s.kind}] {s.name}: {s.data[:100]}")
    return {
        "agent": "data",
        "result": result.answer,
        "status": result.status,
        "approval_id": result.approval_id,
    }
