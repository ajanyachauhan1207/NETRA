"""Run all offline deterministic NETRA test suites."""

import subprocess
import sys

SUITES = [
    "evals.test_security",
    "evals.test_memory",
    "evals.test_policies",
    "evals.test_contracts",
    "evals.test_efficiency",
    "evals.test_knowledge_graph",
    "evals.test_agents_tools",
    "evals.test_jobs",
    "evals.test_neural_router",
    "evals.test_industrial",
    "evals.test_multinode",
    "evals.test_rbac_migrations",
    "evals.test_plugins",
    "evals.test_ecosystem",
    "evals.test_workflows_ux",
]


def main() -> int:
    failed = []
    for mod in SUITES:
        print(f"=== {mod} ===")
        r = subprocess.run([sys.executable, "-m", mod], capture_output=False)
        if r.returncode != 0:
            failed.append(mod)
        print()
    if failed:
        print(f"FAILED SUITES: {failed}")
        return 1
    print(f"ALL {len(SUITES)} SUITES PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
