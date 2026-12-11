"""NETRA Eval: checks that an agent's answer is grounded in its tool evidence."""

import json
import re

from core.llm import ask
from core.models import EvaluationReport, TaskState

_NUM = re.compile(r"(?<![\w.\-])-?\d+(?:\.\d+)?")
_URL = re.compile(r"https?://[^\s)\]>\"'`*,]+")

JUDGE_PROMPT = """You are NETRA Eval, a strict fact checker.
Evidence is the raw tool output an agent saw. Answer is what the agent wrote.
List claims in the answer that the evidence does NOT support:
wrong numbers, wrong metric names, invented facts, invented sources.
Ignore anything under a heading called "Unverified background".
Reply with JSON only:
{{"score": <1 to 5, 5 means fully grounded>, "unsupported": ["claim"]}}

Evidence:
{evidence}

Answer:
{answer}"""


def _evidence_numbers(text: str) -> list[float]:
    """Decimals and integers of 100 or more. Small integers match too much."""
    out = []
    for m in _NUM.findall(text):
        try:
            v = float(m)
        except ValueError:
            continue
        if "." in m or abs(v) >= 100:
            out.append(v)
    return out


def _checkable_numbers(text: str) -> set[float]:
    """Decimals and integers of 100 or more. Skip years and list markers."""
    out = set()
    for m in _NUM.findall(text):
        try:
            v = float(m)
        except ValueError:
            continue
        if "." not in m and (abs(v) < 100 or 1900 <= v <= 2100):
            continue
        out.add(v)
    return out


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= max(0.0051, 0.0005 * abs(b))


def _count_ratios(evidence: str) -> list[float]:
    """Ratios of evidence counts. Explains derived values like 212/569."""
    counts = sorted(
        {
            int(m)
            for m in re.findall(r"(?<![\w.\-])\d+(?![\w.])", evidence)
            if 10 <= int(m) <= 100000
        }
    )[:40]
    return [a / b for a in counts for b in counts if a != b]


def _supported(n: float, ev: list[float], ratios: list[float]) -> bool:
    """True if an evidence number or a ratio of counts explains n."""
    for e in ev:
        if _close(n, e):
            return True
        if n > 1 and _close(n / 100, e):
            return True
    for r in ratios:
        if _close(n, r) or (n > 1 and _close(n, r * 100)):
            return True
    return False


def ungrounded_numbers(answer: str, evidence: str) -> list[float]:
    """Numbers in the answer that no evidence number explains."""
    ev = _evidence_numbers(evidence)
    ratios = _count_ratios(evidence)
    return sorted(
        n for n in _checkable_numbers(answer) if not _supported(n, ev, ratios)
    )

def ungrounded_urls(answer: str, evidence: str) -> list[str]:
    """URLs in the answer that never appeared in tool output."""
    urls = {u.rstrip(".,;/") for u in _URL.findall(answer)}
    return sorted(u for u in urls if u not in evidence)


def _judge(answer: str, evidence: str) -> dict:
    raw = ask(
        JUDGE_PROMPT.format(evidence=evidence[:12000], answer=answer[:6000])
    )
    match = re.search(r"\{.*\}", raw, re.S)
    try:
        data = json.loads(match.group(0)) if match else {}
        return {
            "judge_score": int(data.get("score", 0)),
            "unsupported_claims": list(data.get("unsupported", []))[:10],
        }
    except (json.JSONDecodeError, ValueError, TypeError):
        return {"judge_score": 0, "unsupported_claims": ["judge parse failed"]}


def evaluate(module, task: str) -> dict:
    """Run an agent module on a task, then audit its answer."""
    out = module.run(TaskState(task=task))
    res = module._agent.last_result
    evidence = "\n".join(s.data for s in res.steps if s.kind == "tool_result")
    report = {
        "agent": out["agent"],
        "task": task,
        "seconds": round(res.seconds, 1),
        "tool_errors": res.tool_errors,
        "no_evidence": not evidence,
        "ungrounded_numbers": ungrounded_numbers(res.answer, evidence),
        "ungrounded_urls": ungrounded_urls(res.answer, evidence),
    }
    report.update(_judge(res.answer, evidence))
    return report


def evaluate_report(module, task: str) -> EvaluationReport:
    """Run an agent module on a task and return a typed EvaluationReport."""
    r = evaluate(module, task)
    passed = (
        not r["no_evidence"]
        and not r["ungrounded_numbers"]
        and not r["ungrounded_urls"]
        and int(r.get("judge_score") or 0) >= 4
    )
    return EvaluationReport(
        task=task,
        agent=r["agent"],
        ungrounded_numbers=r["ungrounded_numbers"],
        ungrounded_urls=r["ungrounded_urls"],
        judge_score=r.get("judge_score"),
        unsupported_claims=r.get("unsupported_claims", []),
        passed=passed,
    )


def check_grounding(answer: str, evidence: str) -> str:
    """Tool: check whether numbers and URLs in answer are grounded in evidence."""
    nums = ungrounded_numbers(answer, evidence)
    urls = ungrounded_urls(answer, evidence)
    return json.dumps({"ungrounded_numbers": nums, "ungrounded_urls": urls, "grounded": not nums and not urls})


from core.agent import BaseAgent  # noqa: E402


class EvaluationAgent(BaseAgent):
    name = "eval"
    max_steps = 6
    system_prompt = (
        "You are NETRA Evaluation Agent, the 8th specialist capability.\n"
        "Verify claims, numbers, URLs, and output quality against provided evidence."
    )


_agent = EvaluationAgent(tools=[check_grounding])


def run(state: TaskState) -> dict[str, str]:
    """Run EvaluationAgent as a runtime specialist."""
    res = _agent.run(state.task, require_approval=state.require_approval, tier=state.tier)
    return {
        "agent": "eval",
        "result": res.answer,
        "status": res.status,
        "approval_id": res.approval_id,
    }


def verify_software(answer: str, evidence: str = "") -> dict:
    """Deterministic software verification: checks execution evidence, exit codes, and static risks."""
    failures: list[str] = []
    if not (answer or "").strip():
        failures.append("empty_software_output")
    if "exit=" in evidence and "exit=0" not in evidence:
        failures.append("nonzero_exit_code_in_execution")
    for risky in ("eval(", "exec(", "shell=True", "pickle.loads"):
        if risky in answer and "avoid" not in answer.lower():
            failures.append(f"static_risk_detected:{risky}")
    return {"domain": "software", "passed": len(failures) == 0, "failures": failures}


def verify_research(answer: str, evidence: str = "") -> dict:
    """Deterministic research verification: checks URLs, numbers, and citation grounding."""
    failures: list[str] = []
    if not (answer or "").strip():
        failures.append("empty_research_output")
    if evidence:
        nums = ungrounded_numbers(answer, evidence)
        urls = ungrounded_urls(answer, evidence)
        if nums:
            failures.append(f"ungrounded_numbers:{nums[:5]}")
        if urls:
            failures.append(f"ungrounded_urls:{urls[:5]}")
    return {"domain": "research", "passed": len(failures) == 0, "failures": failures}


def verify_analytical(answer: str, evidence: str = "") -> dict:
    """Deterministic analytical verification: checks numeric grounding and non-empty metrics."""
    failures: list[str] = []
    if not (answer or "").strip():
        failures.append("empty_analytical_output")
    if not _NUM.search(answer or ""):
        failures.append("missing_quantitative_metrics")
    if evidence:
        nums = ungrounded_numbers(answer, evidence)
        if nums:
            failures.append(f"ungrounded_numbers:{nums[:5]}")
    return {"domain": "analytical", "passed": len(failures) == 0, "failures": failures}


def verify_task_output(domain: str, answer: str, evidence: str = "") -> dict:
    """Dispatch deterministic verification by task domain."""
    d = (domain or "").strip().lower()
    if d in ("code", "software", "deploy", "security"):
        return verify_software(answer, evidence)
    if d in ("data", "ml", "analytical"):
        return verify_analytical(answer, evidence)
    return verify_research(answer, evidence)
    """NETRA Eval: checks that an agent's answer is grounded in its tool evidence."""

import json
import re

from core.llm import ask
from core.models import EvaluationReport, TaskState

_NUM = re.compile(r"(?<![\w.\-])-?\d+(?:\.\d+)?")
_URL = re.compile(r"https?://[^\s)\]>\"'`*,]+")

JUDGE_PROMPT = """You are NETRA Eval, a strict fact checker.
Evidence is the raw tool output an agent saw. Answer is what the agent wrote.
List claims in the answer that the evidence does NOT support:
wrong numbers, wrong metric names, invented facts, invented sources.
Reply with JSON only:
{{"score": <1 to 5, 5 means fully grounded>, "unsupported": ["claim"]}}

Evidence:
{evidence}

Answer:
{answer}"""


def _evidence_numbers(text: str) -> list[float]:
    """Decimals and integers of 100 or more. Small integers match too much."""
    out = []
    for m in _NUM.findall(text):
        try:
            v = float(m)
        except ValueError:
            continue
        if "." in m or abs(v) >= 100:
            out.append(v)
    return out


def _checkable_numbers(text: str) -> set[float]:
    """Decimals and integers of 100 or more. Skip years and list markers."""
    out = set()
    for m in _NUM.findall(text):
        try:
            v = float(m)
        except ValueError:
            continue
        if "." not in m and (abs(v) < 100 or 1900 <= v <= 2100):
            continue
        out.add(v)
    return out


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= max(0.0051, 0.0005 * abs(b))


def _supported(n: float, ev: list[float]) -> bool:
    """True if an evidence number explains n. Percent form allowed above 1."""
    for e in ev:
        if _close(n, e):
            return True
        if n > 1 and _close(n / 100, e):
            return True
    return False


def ungrounded_numbers(answer: str, evidence: str) -> list[float]:
    """Numbers in the answer that no evidence number explains."""
    ev = _evidence_numbers(evidence)
    return sorted(n for n in _checkable_numbers(answer) if not _supported(n, ev))


def ungrounded_urls(answer: str, evidence: str) -> list[str]:
    """URLs in the answer that never appeared in tool output."""
    urls = {u.rstrip(".,;/") for u in _URL.findall(answer)}
    return sorted(u for u in urls if u not in evidence)


def _judge(answer: str, evidence: str) -> dict:
    raw = ask(
        JUDGE_PROMPT.format(evidence=evidence[:40000], answer=answer[:6000])
    )
    match = re.search(r"\{.*\}", raw, re.S)
    try:
        data = json.loads(match.group(0)) if match else {}
        return {
            "judge_score": int(data.get("score", 0)),
            "unsupported_claims": list(data.get("unsupported", []))[:10],
        }
    except (json.JSONDecodeError, ValueError, TypeError):
        return {"judge_score": 0, "unsupported_claims": ["judge parse failed"]}


def evaluate(module, task: str) -> dict:
    """Run an agent module on a task, then audit its answer."""
    out = module.run(TaskState(task=task))
    res = module._agent.last_result
    evidence = "\n".join(s.data for s in res.steps if s.kind == "tool_result")
    report = {
        "agent": out["agent"],
        "task": task,
        "seconds": round(res.seconds, 1),
        "tool_errors": res.tool_errors,
        "no_evidence": not evidence,
        "ungrounded_numbers": ungrounded_numbers(res.answer, evidence),
        "ungrounded_urls": ungrounded_urls(res.answer, evidence),
    }
    report.update(_judge(res.answer, evidence))
    return report


def evaluate_report(module, task: str) -> EvaluationReport:
    """Run an agent module on a task and return a typed EvaluationReport."""
    r = evaluate(module, task)
    passed = (
        not r["no_evidence"]
        and not r["ungrounded_numbers"]
        and not r["ungrounded_urls"]
        and int(r.get("judge_score") or 0) >= 4
    )
    return EvaluationReport(
        task=task,
        agent=r["agent"],
        ungrounded_numbers=r["ungrounded_numbers"],
        ungrounded_urls=r["ungrounded_urls"],
        judge_score=r.get("judge_score"),
        unsupported_claims=r.get("unsupported_claims", []),
        passed=passed,
    )


def check_grounding(answer: str, evidence: str) -> str:
    """Tool: check whether numbers and URLs in answer are grounded in evidence."""
    nums = ungrounded_numbers(answer, evidence)
    urls = ungrounded_urls(answer, evidence)
    return json.dumps({"ungrounded_numbers": nums, "ungrounded_urls": urls, "grounded": not nums and not urls})


from core.agent import BaseAgent  # noqa: E402


class EvaluationAgent(BaseAgent):
    name = "eval"
    max_steps = 6
    system_prompt = (
        "You are NETRA Evaluation Agent, the 8th specialist capability.\n"
        "Verify claims, numbers, URLs, and output quality against provided evidence."
    )


_agent = EvaluationAgent(tools=[check_grounding])


def run(state: TaskState) -> dict[str, str]:
    """Run EvaluationAgent as a runtime specialist."""
    res = _agent.run(state.task, require_approval=state.require_approval, tier=state.tier)
    return {
        "agent": "eval",
        "result": res.answer,
        "status": res.status,
        "approval_id": res.approval_id,
    }


def verify_software(answer: str, evidence: str = "") -> dict:
    """Deterministic software verification: checks execution evidence, exit codes, and static risks."""
    failures: list[str] = []
    if not (answer or "").strip():
        failures.append("empty_software_output")
    if "exit=" in evidence and "exit=0" not in evidence:
        failures.append("nonzero_exit_code_in_execution")
    for risky in ("eval(", "exec(", "shell=True", "pickle.loads"):
        if risky in answer and "avoid" not in answer.lower():
            failures.append(f"static_risk_detected:{risky}")
    return {"domain": "software", "passed": len(failures) == 0, "failures": failures}


def verify_research(answer: str, evidence: str = "") -> dict:
    """Deterministic research verification: checks URLs, numbers, and citation grounding."""
    failures: list[str] = []
    if not (answer or "").strip():
        failures.append("empty_research_output")
    if evidence:
        nums = ungrounded_numbers(answer, evidence)
        urls = ungrounded_urls(answer, evidence)
        if nums:
            failures.append(f"ungrounded_numbers:{nums[:5]}")
        if urls:
            failures.append(f"ungrounded_urls:{urls[:5]}")
    return {"domain": "research", "passed": len(failures) == 0, "failures": failures}


def verify_analytical(answer: str, evidence: str = "") -> dict:
    """Deterministic analytical verification: checks numeric grounding and non-empty metrics."""
    failures: list[str] = []
    if not (answer or "").strip():
        failures.append("empty_analytical_output")
    if not _NUM.search(answer or ""):
        failures.append("missing_quantitative_metrics")
    if evidence:
        nums = ungrounded_numbers(answer, evidence)
        if nums:
            failures.append(f"ungrounded_numbers:{nums[:5]}")
    return {"domain": "analytical", "passed": len(failures) == 0, "failures": failures}


def verify_task_output(domain: str, answer: str, evidence: str = "") -> dict:
    """Dispatch deterministic verification by task domain."""
    d = (domain or "").strip().lower()
    if d in ("code", "software", "deploy", "security"):
        return verify_software(answer, evidence)
    if d in ("data", "ml", "analytical"):
        return verify_analytical(answer, evidence)
    return verify_research(answer, evidence)