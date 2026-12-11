"""Planner: split a goal into steps, run agents, self-check, merge results."""

import json
import re
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from agents import code, data, deploy, ml, research, security, vision
from agents.eval_agent import _judge, ungrounded_numbers, ungrounded_urls
from cie import AgentHandoff, build_agent_context, build_handoff, get_cie_metrics, get_memory_store
from core import knowledge_graph, memory
from core.llm import ask
from core.neural_router import predict_tier, predict_workflow
from core.plugins import get_plugin_module, list_plugins
from core.telemetry import record_latency
from core.trace import emit_progress
from core.models import (
    ArtifactReference,
    PlanResponse,
    StructuredAgentResult,
    TaskState,
    ToolCallRecord,
)

AGENTS = {
    "research": research,
    "code": code,
    "data": data,
    "ml": ml,
    "vision": vision,
    "deploy": deploy,
    "security": security,
}
MAX_RETRIES = 1

PLAN_PROMPT = """You are NETRA Core, a planner.
Split the goal into 1 to 6 ordered steps. Each step uses one agent:
- research: find and summarize information from the web
- code: write, run and debug Python code in a workspace
- data: inspect, clean and analyze datasets or CSVs in the workspace
- ml: analyze a CSV in the workspace, train and compare models
- vision: extract text (OCR) or analyze images, screenshots, charts and PDFs
- deploy: prepare Dockerfiles, env templates, health checks, logs and rollbacks
- security: scan the project for leaked secrets, risky code and unsafe tool access
Use the fewest steps needed. Later steps can use earlier results.
Independent steps that can run at the same time may share the same integer "parallel_group".
Reply with JSON only, a list like:
[{{"agent": "research", "instruction": "...", "parallel_group": 1}}]

Goal: {task}"""

SUMMARY_PROMPT = """You are NETRA Core. Combine the step results into one
clear final answer for the goal. Keep real numbers and URLs. Do not invent.
If a step is marked FLAGGED, say what is uncertain.

Goal: {task}

Step results:
{context}"""


def _all_agents() -> dict:
    """Core agents plus any dynamically loaded plugins."""
    merged = dict(AGENTS)
    for p in list_plugins():
        mod = get_plugin_module(p["name"])
        if mod is not None:
            merged[p["name"]] = mod
    return merged


def _plan_prompt(task: str) -> str:
    plugins = list_plugins()
    if not plugins:
        return PLAN_PROMPT.format(task=task)
    extra = "\n".join(f"- {p['name']}: {p['description']}" for p in plugins)
    return PLAN_PROMPT.replace(
        "Use the fewest steps needed.",
        f"{extra}\nUse the fewest steps needed.",
    ).format(task=task)


def make_plan(task: str) -> list[dict]:
    """Use the Neural Orchestrator workflow head when confident, else ask the LLM."""
    try:
        wf = predict_workflow(task)
        if wf:
            print(f"[plan] neural workflow -> {[s['agent'] for s in wf]}")
            return wf
    except Exception:
        pass
    raw = ask(_plan_prompt(task), tier="fast")
    match = re.search(r"\[.*\]", raw, re.S)
    try:
        steps = json.loads(match.group(0)) if match else []
    except json.JSONDecodeError:
        steps = []
    available = _all_agents()
    valid = [
        s
        for s in steps
        if isinstance(s, dict)
        and s.get("agent") in available
        and s.get("instruction")
    ]
    return valid[:6] or [{"agent": "research", "instruction": task}]


def _check_code(steps) -> list[str]:
    """Code must have been run, and its last run must have passed."""
    runs = [s for s in steps if s.kind == "tool_result" and s.name == "run_python"]
    if not runs:
        return ["code was never executed with run_python"]
    if not runs[-1].data.startswith("exit=0"):
        return ["the last run_python call did not exit cleanly"]
    return []


def _extract_artifacts(steps) -> list[ArtifactReference]:
    """Extract referenced output files from tool results."""
    artifacts: list[ArtifactReference] = []
    seen: set[str] = set()
    for s in steps:
        if s.kind != "tool_result":
            continue
        try:
            payload = json.loads(s.data)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(payload, dict):
            continue
        for key in ("output_file", "dockerfile", "dockerignore", "model_path"):
            val = payload.get(key)
            if isinstance(val, str) and val and val not in seen:
                seen.add(val)
                artifacts.append(ArtifactReference(path=val, kind=key))
    return artifacts


def _extract_tool_calls(steps) -> list[ToolCallRecord]:
    """Pair tool_call and tool_result steps into structured records."""
    records: list[ToolCallRecord] = []
    pending_args: dict[str, str] = {}
    for s in steps:
        if s.kind == "tool_call":
            pending_args[s.name] = s.data[:300]
        elif s.kind == "tool_result":
            is_err = s.data.startswith("Tool error") or (
                s.data.startswith("exit=") and not s.data.startswith("exit=0")
            )
            records.append(
                ToolCallRecord(
                    name=s.name,
                    args=pending_args.pop(s.name, ""),
                    output_preview=s.data[:300],
                    is_error=is_err,
                )
            )
    return records


def _run_once(name: str, instruction: str):
    """Run one agent once. Return (answer, evidence, problems, res)."""
    t0 = time.perf_counter()
    module = _all_agents()[name]
    try:
        chosen_tier = predict_tier(instruction)["tier"]
    except Exception:
        chosen_tier = "balanced"
    try:
        out = module.run(TaskState(task=instruction, tier=chosen_tier))
    except Exception as e:
        record_latency("agent_ms", (time.perf_counter() - t0) * 1000.0)
        return "", "", [f"agent crashed: {e}"], None
    record_latency("agent_ms", (time.perf_counter() - t0) * 1000.0)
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
    return answer, evidence, problems, res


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
    answer, evidence, problems, res = best
    status = "ok" if not problems else "FLAGGED"
    structured = StructuredAgentResult(
        agent=name,  # type: ignore[arg-type]
        status=status,
        summary=answer,
        evidence=[s.data[:500] for s in res.steps if s.kind == "tool_result"]
        if res
        else [],
        artifacts=_extract_artifacts(res.steps) if res else [],
        warnings=problems,
        uncertainty="; ".join(problems) if problems else "",
        tool_calls=_extract_tool_calls(res.steps) if res else [],
        seconds=res.seconds if res else 0.0,
        tokens=res.tokens if res else 0,
    )
    return {
        "answer": answer,
        "evidence": evidence,
        "problems": problems,
        "attempts": attempts,
        "structured": structured,
    }


def _group_stages(plan: list[dict]) -> list[list[tuple[int, dict]]]:
    """Group plan steps into sequential stages by parallel_group."""
    stages: list[list[tuple[int, dict]]] = []
    by_group: dict[int, list[tuple[int, dict]]] = {}
    next_seq = 1000
    for idx, step in enumerate(plan, 1):
        pg = step.get("parallel_group")
        if isinstance(pg, int):
            key = pg
        else:
            next_seq += 1
            key = next_seq
        if key not in by_group:
            by_group[key] = []
            stages.append(by_group[key])
        by_group[key].append((idx, step))
    return stages


def _judge_claims(answer: str, evidence: str) -> list[str]:
    """Run EvalAgent LLM-as-judge and return unsupported claim warnings if score < 4."""
    if not evidence or not answer:
        return []
    try:
        j = _judge(answer, evidence)
        if int(j.get("judge_score") or 5) < 4 and j.get("unsupported_claims"):
            return [f"judge flagged unsupported claims: {j['unsupported_claims']}"]
    except Exception:
        pass
    return []


def run_plan(task: str, use_judge: bool = True) -> dict:
    """Plan, run each stage (in parallel when grouped) with CIE context routing, then merge."""
    plan = make_plan(task)
    task_id = uuid.uuid4().hex[:12]
    mem_store = get_memory_store()
    cie_metrics = get_cie_metrics()
    steps, structured_steps, context, all_evidence = [], [], "", ""
    handoffs: list[AgentHandoff] = []

    for stage in _group_stages(plan):
        stage_inputs = []
        for idx, step in stage:
            step_handoffs = [h.model_copy(update={"dest_agent": step["agent"]}) for h in handoffs]
            pkg = build_agent_context(
                agent_id=step["agent"],
                task=step["instruction"],
                task_id=task_id,
                handoffs=step_handoffs,
                store=mem_store,
            )
            instruction = pkg.rendered_context if step_handoffs else step["instruction"]
            print(f"[plan] step {idx}: {step['agent']} (cie={pkg.compressed_tokens}tok) -> {step['instruction'][:80]}")
            stage_inputs.append((idx, step, instruction))

        if len(stage_inputs) == 1:
            idx, step, instruction = stage_inputs[0]
            emit_progress("plan_step_start", {"step": idx, "agent": step["agent"]})
            stage_results = [(idx, step, _run_step(step["agent"], instruction))]
        else:
            for idx, step, _ in stage_inputs:
                emit_progress("plan_step_start", {"step": idx, "agent": step["agent"]})
            with ThreadPoolExecutor(max_workers=min(len(stage_inputs), 3)) as pool:
                futs = [
                    (idx, step, pool.submit(_run_step, step["agent"], instruction))
                    for idx, step, instruction in stage_inputs
                ]
                stage_results = [(idx, step, f.result()) for idx, step, f in futs]

        for idx, step, r in stage_results:
            status = "ok" if not r["problems"] else "FLAGGED"
            emit_progress("plan_step_done", {"step": idx, "agent": step["agent"], "status": status})
            steps.append(
                {
                    "step": idx,
                    "agent": step["agent"],
                    "instruction": step["instruction"],
                    "status": status,
                    "attempts": r["attempts"],
                    "problems": r["problems"],
                    "result": r["answer"],
                }
            )
            st = r["structured"]
            structured_steps.append(st)
            all_evidence += "\n" + r["evidence"]
            arts = [a.path for a in st.artifacts]
            if arts:
                mem_store.add_task_memory(
                    task_id,
                    "artifacts",
                    f"Artifacts from {step['agent']}: {', '.join(arts)}",
                    source=step["agent"],
                )
            handoff = build_handoff(
                source_agent=step["agent"],
                dest_agent="*",
                task_id=task_id,
                status=status,
                answer=r["answer"],
                artifacts=arts,
                problems=r["problems"],
                confidence=0.95 if status == "ok" else 0.55,
            )
            handoffs.append(handoff)
            mem_store.add_handoff(handoff)
            cie_metrics.record_execution(
                agent_id=step["agent"],
                input_tokens=max(0, st.tokens // 2),
                output_tokens=max(0, st.tokens - (st.tokens // 2)),
                latency_ms=st.seconds * 1000.0,
                completed=(status == "ok"),
                rework=(r["attempts"] > 1),
            )
            body = "; ".join(handoff.key_findings) or (r["answer"][:1200] or "(no answer produced)")
            art_line = f"Artifacts produced: {arts}\n" if arts else ""
            context += f"\nStep {idx} ({step['agent']}) [{status}]:\n{art_line}{body}\n"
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
        if use_judge:
            final_problems.extend(_judge_claims(final, all_evidence))
    all_ok = not final_problems and all(s["status"] == "ok" for s in steps)
    if all_ok:
        try:
            memory.add(f"Goal: {task}\n\nResult: {final[:2000]}", "plan_run", "planner")
        except Exception:
            pass
        try:
            goal_node = f"goal:{task[:80]}"
            for s in structured_steps:
                agent_node = f"agent:{s.agent}"
                knowledge_graph.add_edge(goal_node, "used_agent", agent_node)
                for art in s.artifacts:
                    knowledge_graph.add_edge(
                        agent_node, "produced", f"artifact:{art.path}"
                    )
        except Exception:
            pass
    return PlanResponse(
        task=task,
        plan=plan,
        steps=steps,
        structured_steps=structured_steps,
        final=final,
        final_problems=final_problems,
        all_ok=all_ok,
    ).model_dump()