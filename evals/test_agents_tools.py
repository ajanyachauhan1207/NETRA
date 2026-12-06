"""Deterministic tests for data, vision, deploy tools, routing, and memory API."""

import json
import tempfile
from pathlib import Path

from types import SimpleNamespace
from unittest.mock import patch

from agents import eval_agent
from api.main import memory_summary, search_memory
from core import data_tools, deploy_tools, ml_tools, sec_tools, tools, vision_tools
from core.agent import AgentResult, Step
from core.orchestrator import _keyword_route


def main() -> None:
    results: list[tuple[str, bool]] = []

    # Routing checks across all 7 routed agents
    results.append(("routes security", _keyword_route("audit code security") == "security"))
    results.append(("routes vision", _keyword_route("ocr this screenshot.png") == "vision"))
    results.append(("routes deploy", _keyword_route("prepare docker deploy") == "deploy"))
    results.append(("routes ml", _keyword_route("train churn model") == "ml"))
    results.append(("routes data", _keyword_route("inspect csv for missing values") == "data"))
    results.append(("routes code", _keyword_route("refactor this python function") == "code"))
    results.append(("routes research", _keyword_route("explain quantum computing") == "research"))

    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp).resolve()
        orig_ws = tools.WORKSPACE
        orig_vws = vision_tools.WORKSPACE
        tools.WORKSPACE = ws
        vision_tools.WORKSPACE = ws
        try:
            # Data tools
            (ws / "d.csv").write_text("id,x,y\n1,10,0\n1,10,0\n2,,1\n3,200,1\n")
            insp = json.loads(data_tools.inspect_dataset("d.csv"))
            results.append(("data inspect finds duplicates", insp["duplicates"] == 1))
            results.append(("data inspect finds missing", insp["missing"] == {"x": 1}))
            cln = json.loads(data_tools.clean_dataset("d.csv"))
            results.append(("data clean drops dup", cln["rows"] == 3))
            cor = json.loads(data_tools.analyze_correlations("d.csv", target="y"))
            results.append(("data corr suggests task", cor["suggested_task"] == "classification"))
            piv = json.loads(data_tools.pivot_summary("d_cleaned.csv", "y", "x", "mean"))
            results.append(("data pivot summarizes groups", "0" in piv["groups"] and "1" in piv["groups"]))
            fe = json.loads(data_tools.engineer_features("d_cleaned.csv", ratio_pairs="x/id", log_cols="x"))
            results.append(("data engineer_features creates cols", len(fe["created_features"]) == 2))
            ch = json.loads(data_tools.generate_chart("d_cleaned.csv", x_col="x", kind="hist", output_path="hist.png"))
            results.append(("data generate_chart writes PNG", (ws / ch["output_file"]).is_file()))

            # Code tools
            (ws / "mod.py").write_text("def greet():\n    return 'hi'\n")
            results.append(("code search_workspace finds def", "mod.py:1:" in tools.search_workspace("def greet")))
            results.append(("code edit_workspace_file edits", tools.edit_workspace_file("mod.py", "'hi'", "'hello'") == "Edited mod.py"))
            results.append(("code edit applied", "'hello'" in (ws / "mod.py").read_text()))

            # Vision tools
            png = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + (32).to_bytes(4, "big") + (24).to_bytes(4, "big")
            (ws / "chart.png").write_bytes(png)
            vis_list = json.loads(vision_tools.list_visual_files())
            results.append(("vision lists png", "chart.png" in vis_list["files"]))
            meta = json.loads(vision_tools.inspect_visual_metadata("chart.png"))
            results.append(("vision reads png dimensions", meta["width"] == 32 and meta["height"] == 24))

            # Deploy tools
            df = json.loads(deploy_tools.prepare_dockerfile())
            results.append(("deploy writes Dockerfile", (ws / df["dockerfile"]).is_file()))
            comp = json.loads(deploy_tools.prepare_compose())
            results.append(("deploy writes docker-compose.yml", (ws / comp["output_file"]).is_file()))
            ci = json.loads(deploy_tools.prepare_ci_workflow())
            results.append(("deploy writes ci.yml", (ws / ci["output_file"]).is_file()))
            results.append(("deploy blocks invalid port", deploy_tools.prepare_dockerfile(port=80).startswith("Error:")))
            results.append(("deploy blocks external health URL", deploy_tools.check_health("http://example.com").startswith("Error:")))

            # Security AST scan
            orig_root = sec_tools.ROOT
            sec_tools.ROOT = ws
            try:
                (ws / "risky.py").write_text("eval('1+1')\n")
                ast_res = json.loads(sec_tools.scan_ast_risks())
                results.append(("security AST detects eval", ast_res["count"] >= 1))
            finally:
                sec_tools.ROOT = orig_root

            # ML tools: binary roc_auc, regression mae/rmse, tune_best_model, predict_with_model
            orig_model_path = ml_tools.MODEL_PATH
            ml_tools.MODEL_PATH = ws / "models" / "best_model.joblib"
            try:
                rows_clf = "\n".join(
                    f"{i},{i * 2},{1 if i >= 10 else 0}" for i in range(20)
                )
                (ws / "clf.csv").write_text("f1,f2,target\n" + rows_clf + "\n")
                res_clf = json.loads(ml_tools.train_and_compare("clf.csv", "target"))
                results.append(("ml binary reports roc_auc", "roc_auc" in res_clf["holdout"]))

                tuned = json.loads(ml_tools.tune_best_model("clf.csv", "target", n_iter=2))
                results.append(("ml tune_best_model succeeds", "best_model" in tuned and "holdout" in tuned))

                (ws / "infer.csv").write_text("f1,f2\n1,2\n15,30\n")
                pred_res = json.loads(ml_tools.predict_with_model("infer.csv"))
                results.append(("ml predict_with_model writes csv", pred_res["rows"] == 2 and (ws / "predictions.csv").is_file()))

                rows_reg = "\n".join(f"{i},{i * 3.5}" for i in range(20))
                (ws / "reg.csv").write_text("x,y\n" + rows_reg + "\n")
                res_reg = json.loads(ml_tools.train_and_compare("reg.csv", "y"))
                results.append(
                    ("ml regression reports mae & rmse", {"r2", "mae", "rmse"} <= set(res_reg["holdout"]))
                )
            finally:
                ml_tools.MODEL_PATH = orig_model_path
        finally:
            tools.WORKSPACE = orig_ws
            vision_tools.WORKSPACE = orig_vws

    # EvalAgent typed report
    fake_steps = [Step("tool_result", "recall", "accuracy is 0.95"), Step("final", "research", "Accuracy is 0.95.")]
    fake_res = AgentResult(answer="Accuracy is 0.95.", steps=fake_steps, seconds=0.2, tokens=10)
    fake_mod = SimpleNamespace(
        run=lambda state: {"agent": "research", "result": "Accuracy is 0.95."},
        _agent=SimpleNamespace(last_result=fake_res),
    )
    with patch.object(eval_agent, "ask", return_value='{"score": 5, "unsupported": []}'):
        rep = eval_agent.evaluate_report(fake_mod, "check accuracy")
    results.append(("eval_agent returns passed EvaluationReport", rep.passed is True and rep.judge_score == 5))

    # Memory API endpoints
    ms = memory_summary()
    results.append(("memory stats returns total_chunks", "total_chunks" in ms and "by_kind" in ms))
    sm = search_memory(q="", k=4)
    results.append(("memory search handles empty query", sm["hits"] == []))

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
