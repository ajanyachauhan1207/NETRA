"""Planner: split a goal into steps, run agents, self-check, merge results."""

import json
import re

from agents import code, ml, research, security
from agents.eval_agent import ungrounded_numbers, ungrounded_urls
from core import memory
from core.llm import ask
from core.models import TaskState

AGENTS = {"research": research, "code": code, "ml": ml, "security": security}
MAX_RETRIES = 1

PLAN_PROMPT = """You are NETRA Core, a planner.
Split the goal into 1 to 4 ordered steps. Each step uses one agent:
- research: find and summarize information from the web
- code: write, run and debug Python code in a workspace
- ml: analyze a CSV in the workspace, train and compare models
- security: scan the project for leaked secrets, risky code and unsafe tool access
Use the fewest steps needed. Later steps can use earlier results.
Reply with JSON only, a list like:
[{{"agent": "research", "instruction": "..."}}]

Goal: {task}"""

SUMMARY_PROMPT = """You are NETRA Core. Combine the step results into one
clear final answer for the goal. Keep real numbers and URLs. Do not invent.
If a step is marked FLAGGED, say what is uncertain.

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


def _check_code(steps) -> list[str]:
    """Code must have been run, and its last run must have passed."""
    runs = [s for s in steps if s.kind == "tool_result" and s.name == "run_python"]
    if not runs:
        return ["code was never executed with run_python"]
    if not runs[-1].data.startswith("exit=0"):
        return ["the last run_python call did not exit cleanly"]
    return []


def _run_once(name: str, instruction: str):
    """Run one agent once. Return (answer, evidence, problems)."""
    module = AGENTS[name]
    try:
        out = module.run(TaskState(task=instruction))
    except Exception as e:
        return "", "", [f"agent crashed: {e}"]
    res = module._agent.last_result
    answer = out["result"]
    evidence = "\n".join(s.data for s in res.steps if s.kind == "tool_result")
    problems = []
    if answer.startswith("Stopped:"):
        problems.append("agent hit its step limit without a final answer")
    if name == "code":
        problems += _check_code(res.steps)
    else:
        if not evidence:
            problems.append("no tools were used")
        nums = ungrounded_numbers(answer, evidence)
        urls = ungrounded_urls(answer, evidence)
        if nums:
            problems.append(f"numbers not found in tool output: {nums}")
        if urls:
            problems.append(f"URLs not found in tool output: {urls}")
    return answer, evidence, problems


def _run_step(name: str, instruction: str) -> dict:
    """Run a step, retry with feedback while problems remain."""
    best = _run_once(name, instruction)
    attempts = 1
    for _ in range(MAX_RETRIES):
        if not best[2]:
            break
        feedback = (
            instruction
            + "\n\nYour previous attempt had these problems. "
            + "Fix them using tool output only:\n- "
            + "\n- ".join(best[2])
        )
        print(f"[plan] retrying {name}: {best[2]}")
        again = _run_once(name, feedback)
        attempts += 1
        if again[0] and (len(again[2]) <= len(best[2]) or not best[0]):
            best = again
    answer, evidence, problems = best
    return {
        "answer": answer,
        "evidence": evidence,
        "problems": problems,
        "attempts": attempts,
    }


def run_plan(task: str) -> dict:
    """Plan, run each step with self-checks, then merge into a final answer."""
    plan = make_plan(task)
    steps, context, all_evidence = [], "", ""
    for i, step in enumerate(plan, 1):
        instruction = step["instruction"]
        if context:
            instruction += "\n\nResults from earlier steps:\n" + context
        print(f"[plan] step {i}: {step['agent']} -> {step['instruction'][:80]}")
        r = _run_step(step["agent"], instruction)
        status = "ok" if not r["problems"] else "FLAGGED"
        steps.append(
            {
                "step": i,
                "agent": step["agent"],
                "instruction": step["instruction"],
                "status": status,
                "attempts": r["attempts"],
                "problems": r["problems"],
                "result": r["answer"],
            }
        )
        all_evidence += "\n" + r["evidence"]
        body = r["answer"][:3000] or "(no answer produced)"
        context += f"\nStep {i} ({step['agent']}) [{status}]: {body}\n"
        if r["problems"]:
            context += f"Problems: {r['problems']}\n"

    if len(steps) == 1:
        final = steps[0]["result"]
    else:
        final = ask(SUMMARY_PROMPT.format(task=task, context=context))
    final_problems = []
    if len(steps) > 1:
        nums = ungrounded_numbers(final, all_evidence)
        urls = ungrounded_urls(final, all_evidence)
        if nums:
            final_problems.append(f"numbers not found in tool output: {nums}")
        if urls:
            final_problems.append(f"URLs not found in tool output: {urls}")
    all_ok = not final_problems and all(s["status"] == "ok" for s in steps)
    if all_ok:
        try:
            memory.add(f"Goal: {task}\n\nResult: {final[:2000]}", "plan_run", "planner")
        except Exception:
            pass
    return {
        "task": task,
        "plan": plan,
        "steps": steps,
        "final": final,
        "final_problems": final_problems,
        "all_ok": all_ok,
    }