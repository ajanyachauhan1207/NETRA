"""Run live test tasks against specialist agents. Prints pass/fail, time."""

import time
from agents import code, data, deploy, ml, research, security
from core.models import TaskState

CODE_CASES = [
    ("write fibonacci(n) with tests, run them", ["fib"]),
    ("write a function to reverse a string with tests, run them", ["reverse"]),
]

RESEARCH_CASES = [
    ("what is retrieval augmented generation", ["retriev", "http"]),
    ("what is LangGraph", ["graph", "http"]),
]

DATA_CASES = [
    ("inspect data.csv for shape, missing values, and duplicates", ["569", "31"]),
]

ML_CASES = [
    ("profile data.csv and train classification models on target", ["f1", "target"]),
]

DEPLOY_CASES = [
    ("prepare a Dockerfile and .env.example in workspace/deploy_eval/ with rollback steps", ["rollback"]),
]

SECURITY_CASES = [
    ("audit the project for secrets, risky code, and tool permissions", ["scan"]),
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
    run_suite("data", data, DATA_CASES)
    run_suite("ml", ml, ML_CASES)
    run_suite("deploy", deploy, DEPLOY_CASES)
    run_suite("security", security, SECURITY_CASES)
