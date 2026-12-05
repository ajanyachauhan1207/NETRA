"""Planner: split a goal into steps, run agents in order, merge results."""

import json
import re

from agents import code, ml, research
from core.llm import ask
from core.models import TaskState

AGENTS = {"research": research, "code": code, "ml": ml}

PLAN_PROMPT = """You are NETRA Core, a planner.
Split the goal into 1 to 4 ordered steps. Each step uses one agent:
- research: find and summarize information from the web
- code: write, run and debug Python code in a workspace
- ml: analyze a CSV in the workspace, train and compare models
Use the fewest steps needed. Later steps can use earlier results.
Reply with JSON only, a list like:
[{{"agent": "research", "instruction": "..."}}]

Goal: {task}"""

SUMMARY_PROMPT = """You are NETRA Core. Combine the step results into one
clear final answer for the goal. Keep real numbers and URLs. Do not invent.

Goal: {task}

Step results:
{context}"""


def make_plan(task: str) -> list[dict]:
    """Ask the LLM for a plan. Fall back to one research step."""
    raw = ask(PLAN_PROMPT.format(task=task))
    match = re.search(r"\[.*\]", raw, re.S)
    try:
        steps = json.loads(match.group(0)) if match else []
    except json.JSONDecodeError:
        steps = []
    valid = [
        s
        for s in steps
        if isinstance(s, dict)
        and s.get("agent") in AGENTS
        and s.get("instruction")
    ]
    return valid[:4] or [{"agent": "research", "instruction": task}]


def run_plan(task: str) -> dict:
    """Plan, execute each step in order, then merge into a final answer."""
    plan = make_plan(task)
    steps, context = [], ""
    for i, step in enumerate(plan, 1):
        instruction = step["instruction"]
        if context:
            instruction += "\n\nResults from earlier steps:\n" + context
        print(f"[plan] step {i}: {step['agent']} -> {step['instruction'][:80]}")
        out = AGENTS[step["agent"]].run(TaskState(task=instruction))["result"]
        steps.append(
            {
                "step": i,
                "agent": step["agent"],
                "instruction": step["instruction"],
                "result": out,
            }
        )
        context += f"\nStep {i} ({step['agent']}): {out[:3000]}\n"

    final = steps[0]["result"] if len(steps) == 1 else ask(
        SUMMARY_PROMPT.format(task=task, context=context)
    )
    return {"task": task, "plan": plan, "steps": steps, "final": final}
