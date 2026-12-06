"""Grounding eval: does each answer match its own tool evidence?"""

from agents import data, deploy, ml, research, security
from agents.eval_agent import evaluate

CASES = [
    (ml, "analyze data.csv, predict target, compare models, explain"),
    (research, "what is retrieval augmented generation"),
    (data, "inspect data.csv for missing values, duplicates, and correlations"),
    (deploy, "read recent run logs and prepare a pre-deploy checklist"),
    (security, "scan the project for secrets, risky code, and tool permissions"),
]

if __name__ == "__main__":
    for module, task in CASES:
        r = evaluate(module, task)
        ok = (
            not r["ungrounded_urls"]
            and not r["ungrounded_numbers"]
            and r["judge_score"] >= 4
        )
        print(
            f"{'PASS' if ok else 'FAIL'} | {r['agent']} | "
            f"judge={r['judge_score']} | {r['seconds']}s | {task}"
        )
        print(f"   ungrounded numbers: {r['ungrounded_numbers']}")
        print(f"   ungrounded urls: {r['ungrounded_urls']}")
        for claim in r["unsupported_claims"]:
            print(f"   claim: {claim}")
