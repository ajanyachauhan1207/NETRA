"""Deterministic tests for workflow templates, webhooks, and visual pipeline UI."""

import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from api import main as api_main
from api.main import app
from core import templates


def main() -> None:
    results: list[tuple[str, bool]] = []
    client = TestClient(app)

    with tempfile.TemporaryDirectory() as tmp:
        dbp = Path(tmp) / "tpl.db"
        with patch.object(templates, "DB_PATH", dbp):
            r_ls = client.get("/templates")
            results.append(("GET /templates includes 4 built-ins", r_ls.status_code == 200 and len(r_ls.json()["templates"]) >= 4))

            r_sv = client.post(
                "/templates",
                json={"name": "My Flow", "task": "inspect data.csv", "mode": "task", "agents": ["data"]},
            )
            results.append(("POST /templates saves custom template", r_sv.status_code == 200))
            tid = r_sv.json()["template_id"]

            r_ls2 = client.get("/templates")
            results.append(("saved template appears in list", any(t["template_id"] == tid for t in r_ls2.json()["templates"])))

            with patch.object(api_main, "submit_job", return_value=SimpleNamespace(job_id="wh_job1", status="queued")):
                r_wh = client.post("/webhooks/github_push", json={"template_id": tid})
                results.append(("POST /webhooks triggers template job", r_wh.status_code == 200 and r_wh.json()["job_id"] == "wh_job1"))

                r_wh2 = client.post("/webhooks/ci", json={"task": "audit security", "mode": "task"})
                results.append(("POST /webhooks triggers task job", r_wh2.status_code == 200 and r_wh2.json()["hook"] == "ci"))

            results.append(("POST /webhooks rejects empty payload (400)", client.post("/webhooks/x", json={}).status_code == 400))
            results.append(("DELETE /templates/{id} deletes custom", client.delete(f"/templates/{tid}").status_code == 200))
            results.append(("DELETE built-in returns 404", client.delete("/templates/builtin_dataset_audit").status_code == 404))

    root_html = client.get("/").text
    results.append(("root serves NETRA frontend", "NETRA" in root_html))
    classic_html = client.get("/classic").text
    results.append(("classic dashboard renders templatesBar and pipelineCard", "templatesBar" in classic_html and "pipelineCard" in classic_html))

    # AI Search Engine endpoint (mocked DDGS + LLM)
    from unittest.mock import patch as _patch
    with _patch("core.search_engine.DDGS") as mock_ddgs, _patch("core.search_engine.ask", return_value="NETRA is an AI platform [1]."):
        mock_ddgs.return_value.text.return_value = [
            {"title": "NETRA Docs", "href": "https://example.com/netra", "body": "Modular AI orchestrator."}
        ]
        r_srch = client.post("/search", json={"query": "what is NETRA", "tier": "fast"})
        sdata = r_srch.json()
        results.append(
            (
                "POST /search returns synthesized answer and sources",
                r_srch.status_code == 200
                and "[1]" in sdata.get("answer", "")
                and len(sdata.get("sources", [])) >= 1,
            )
        )

    with _patch("core.search_engine.DDGS") as mock_ddgs, _patch(
        "core.search_engine.generate_stream", return_value=iter(["NETRA ", "streams fast [1]."])
    ):
        mock_ddgs.return_value.text.return_value = [
            {"title": "NETRA Docs", "href": "https://example.com/netra", "body": "Modular AI orchestrator."}
        ]
        r_stream = client.post("/search/stream", json={"query": "what is NETRA", "tier": "fast"})
        stext = r_stream.text
        results.append(
            (
                "POST /search/stream emits SSE sources, chunks, and done",
                r_stream.status_code == 200
                and "event: sources" in stext
                and "event: chunk" in stext
                and "streams fast [1]." in stext
                and "event: done" in stext,
            )
        )

    with _patch("api.main.ask", return_value="Simplified explanation."):
        r_ref = client.post("/output/refine", json={"text": "Complex text", "action": "simplify", "tier": "fast"})
        results.append(
            (
                "POST /output/refine simplifies output",
                r_ref.status_code == 200 and r_ref.json().get("result") == "Simplified explanation.",
            )
        )

    # No-search mode skips DDGS completely
    with _patch("core.search_engine.DDGS") as mock_ddgs, _patch("core.search_engine.ask", return_value="Hello!"):
        r_none = client.post("/search", json={"query": "hi", "tier": "fast", "mode": "none"})
        results.append(
            (
                "POST /search mode=none skips web search",
                r_none.status_code == 200
                and r_none.json().get("mode") == "none"
                and r_none.json().get("sources") == []
                and not mock_ddgs.called,
            )
        )

    # Telemetry endpoint returns latencies, counters, and cache stats
    r_tel = client.get("/telemetry")
    tdata = r_tel.json()
    results.append(
        (
            "GET /telemetry returns latencies, counters, and cache hit rate",
            r_tel.status_code == 200
            and "latencies" in tdata
            and "ttft_ms" in tdata["latencies"]
            and "counters" in tdata
            and "caches" in tdata
            and "overall_cache_hit_rate" in tdata,
        )
    )

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
