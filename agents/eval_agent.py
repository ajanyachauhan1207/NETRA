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