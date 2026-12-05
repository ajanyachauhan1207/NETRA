"""Run test tasks against agents. Prints pass/fail, time, steps."""

import time
from agents import code, research
from core.models import TaskState

CODE_CASES = [
    ("write fibonacci(n) with tests, run them", ["fib"]),
    ("write a function to reverse a string with tests, run them", ["reverse"]),
]

RESEARCH_CASES = [
    ("what is retrieval augmented generation", ["retriev", "http"]),
    ("what is LangGraph", ["graph", "http"]),
]


def check(text: str, needles: list[str]) -> bool:
    low = text.lower()
    return all(n in low for n in needles)


def run_suite(name, module, cases):
    passed = 0
    for task, needles in cases:
        t = time.time()
        out = module.run(TaskState(task=task))["result"]
        ok = check(out, needles)
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'} | {name} | {time.time()-t:.1f}s | {task}")
    print(f"{name}: {passed}/{len(cases)} passed\n")


if __name__ == "__main__":
    run_suite("code", code, CODE_CASES)
    run_suite("research", research, RESEARCH_CASES)