"""Deterministic tests for the local MLP neural router and orchestrator integration."""

import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from api.main import router_predict, router_status, router_train
from core import cli, neural_router, orchestrator, planner
from core.models import TaskState


def main() -> None:
    results: list[tuple[str, bool]] = []
    orig_path = neural_router.BRAIN_PATH
    orig_log = neural_router.LOG_PATH
    orig_cache = neural_router._CACHE

    with tempfile.TemporaryDirectory() as tmp:
        neural_router.BRAIN_PATH = Path(tmp) / "router_brain.joblib"
        neural_router.LOG_PATH = Path(tmp) / "runs.jsonl"
        neural_router._CACHE = None
        try:
            st0 = router_status()
            results.append(("untrained status reports False", st0["trained"] is False))

            # Seed a clean log entry and an errored log entry
            neural_router.LOG_PATH.write_text(
                json.dumps({"agent": "deploy", "task": "build staging container image", "answer": "ok", "tool_errors": 0}) + "\n"
                + json.dumps({"agent": "code", "task": "broken run", "answer": "Stopped: max steps", "tool_errors": 2}) + "\n",
                encoding="utf-8",
            )
            trained = router_train()
            results.append(("trains on all 7 agents", len(trained["classes"]) == 7))
            results.append(("ingests only clean log samples", trained["log_samples"] == 1))
            results.append(("high train accuracy", trained["train_accuracy"] >= 0.9))
            results.append(("reports real 5-fold CV accuracy", trained["cv_accuracy"] >= 0.7))
            results.append(("brain file saved", neural_router.BRAIN_PATH.is_file()))
            results.append(("CLI status exits 0", cli.main(["status"]) == 0))

            st1 = router_status()
            results.append(("trained status reports True", st1["trained"] is True))

            checks = [
                ("scan the repo for hardcoded API keys", "security"),
                ("extract OCR text from invoice screenshot.png", "vision"),
                ("prepare a Dockerfile for FastAPI deployment", "deploy"),
                ("train and compare random forest models on churn.csv", "ml"),
                ("inspect dataset.csv for missing values and outliers", "data"),
                ("write a python function to reverse a list with unit tests", "code"),
                ("compare LangGraph and AutoGen research papers", "research"),
            ]
            for prompt, expected in checks:
                ag, conf = neural_router.predict_agent(prompt)
                results.append((f"neural routes '{expected}' ({conf})", ag == expected))

            # Orchestrator uses neural router without calling LLM
            with patch.object(orchestrator, "ask", side_effect=AssertionError("LLM should not be called")):
                chosen = orchestrator.choose_agent(TaskState(task="scan the repo for leaked API keys"))
            results.append(("orchestrator routes locally with 0 LLM calls", chosen == "security"))

            # Head 2: Multi-step workflow predictor & planner fast-path
            wf = neural_router.predict_workflow("inspect churn.csv, clean missing values, and train classification models")
            results.append(("workflow head predicts data->ml", wf is not None and [s["agent"] for s in wf] == ["data", "ml"]))
            with patch.object(planner, "ask", side_effect=AssertionError("Planner LLM should not be called")):
                plan_steps = planner.make_plan("audit the codebase for secrets and prepare a Dockerfile and CI workflow")
            results.append(("planner uses neural workflow with 0 LLM calls", [s["agent"] for s in plan_steps] == ["security", "deploy"]))

            # Head 3 & 4: Risk + Compute Tier predictors & /router/predict
            r_sens = neural_router.predict_risk("prepare a Dockerfile and write python code")
            r_ro = neural_router.predict_risk("summarize recent papers on LLM reasoning")
            results.append(("risk head flags sensitive task", r_sens["sensitive"] is True))
            results.append(("risk head marks research read-only", r_ro["sensitive"] is False))
            t_fast = neural_router.predict_tier("what is retrieval augmented generation")
            t_pro = neural_router.predict_tier("inspect customer.csv, train churn model, audit security, and prepare Dockerfile")
            results.append(("tier head predicts fast/balanced on simple query", t_fast["tier"] in ("fast", "balanced")))
            results.append(("tier head predicts pro on complex multi-step", t_pro["tier"] == "pro"))
            results.append(("reports risk & tier CV accuracy", trained["risk_cv_accuracy"] >= 0.7 and trained["tier_cv_accuracy"] >= 0.65))
            pred_api = router_predict("extract the error from screenshot.png and debug the python code")
            results.append(("GET /router/predict returns all 4 heads", {"agent", "workflow", "risk", "tier"} <= set(pred_api)))
            results.append(
                (
                    "multi-task strategy includes intent, complexity, search, memory, multi_agent",
                    {"intent", "complexity", "needs_search", "needs_memory", "multi_agent"} <= set(pred_api),
                )
            )
            results.append(
                (
                    "validation metrics include precision, recall, f1, ece",
                    {"cv_precision", "cv_recall", "cv_f1", "ece"} <= set(trained),
                )
            )
            # Versioning & rollback check
            trained_v2 = neural_router.train_router(force=True)
            vers = neural_router.list_router_versions()
            rb = neural_router.rollback_router(trained["version"])
            results.append(
                (
                    "versioning & rollback restores v1",
                    len(vers.get("versions", [])) >= 2
                    and trained_v2.get("version") != trained.get("version")
                    and rb.get("rolled_back_to") == trained.get("version"),
                )
            )
        finally:
            neural_router.BRAIN_PATH = orig_path
            neural_router.LOG_PATH = orig_log
            neural_router._CACHE = orig_cache

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
