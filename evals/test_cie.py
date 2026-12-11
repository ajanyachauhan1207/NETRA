"""Offline deterministic unit & integration tests for NETRA Context Intelligence Engine (CIE)."""

import os
from fastapi.testclient import TestClient

from api.main import app
from cie import (
    AgentHandoff,
    ContextExpansionRequest,
    ContextMemoryStore,
    build_agent_context,
    build_handoff,
    expand_agent_context,
    get_agent_profile,
    get_cie_metrics,
    list_agent_profiles,
)
from cie.cache import ContextCacheManager
from cie.compressor import compress_text
from cie.dedup import deduplicate_context
from cie.schemas import ContextItem, estimate_tokens


def main() -> int:
    results: list[tuple[str, bool]] = []

    # 1. Agent profiles exist for all 7 specialists + env override works
    profs = list_agent_profiles()
    expected_agents = {"research", "code", "data", "ml", "vision", "deploy", "security"}
    results.append(("all 7 specialist profiles registered", expected_agents.issubset(profs.keys())))
    os.environ["NETRA_CIE_BUDGET_CODE"] = "4096"
    results.append(("env token budget override applied", get_agent_profile("code").token_budget == 4096))
    os.environ.pop("NETRA_CIE_BUDGET_CODE", None)

    # 2. 3-layer memory isolation & credential scrubbing & permission enforcement
    store = ContextMemoryStore()
    store.add_task_memory("t1", "tool_results", "GEMINI_API_KEY=AIzaSyDummySecretValue1234567890 ok=true")
    sec_prof = get_agent_profile("security")
    items, _ = store.read_layers(task_id="t1", agent_id="security", profile=sec_prof)
    scrubbed_ok = all("AIzaSyDummy" not in it.content for it in items)
    results.append(("credentials scrubbed in 3-layer memory", scrubbed_ok))
    perm_blocked = False
    try:
        store.add_task_memory("t1", "tool_results", "should fail", profile=sec_prof)
    except PermissionError:
        perm_blocked = True
    results.append(("read-only task memory permission enforced for security", perm_blocked))

    # 3. Deduplication removes exact & near-duplicate items
    d1 = ContextItem(item_id="a", category="artifacts", layer="task", source="s", content="Generated clean_users.csv with 1200 rows and 14 columns for churn modeling.", tokens=16, relevance_score=0.9, content_hash="h1")
    d2 = ContextItem(item_id="b", category="artifacts", layer="task", source="s", content="Generated clean_users.csv with 1200 rows and 14 columns for churn modeling!", tokens=16, relevance_score=0.5, content_hash="h2")
    deduped, removed = deduplicate_context([d1, d2])
    results.append(("dedup removes near-duplicate item", len(deduped) == 1 and removed == 1))

    # 4. Compression preserves numbers and file paths
    long_txt = (
        "Background chatter about unrelated weather. " * 20
        + "Saved clean_users.csv with 1200 rows and F1=0.91. "
        + "More filler sentences without useful facts. " * 20
    )
    comp = compress_text(long_txt, target_tokens=30, query="clean_users.csv F1")
    results.append(("compression preserves file path and metric", "clean_users.csv" in comp and "0.91" in comp and estimate_tokens(comp) <= 40))

    # 5. build_agent_context + handoffs + cache version invalidation
    cache = ContextCacheManager()
    h = build_handoff(
        source_agent="data",
        dest_agent="ml",
        task_id="t_pipe",
        status="ok",
        answer="Cleaned churn.csv (1500 rows, 0 nulls). Ready for XGBoost training.",
        artifacts=["churn_clean.csv"],
    )
    pkg1 = build_agent_context(agent_id="ml", task="train classifier on churn_clean.csv", task_id="t_pipe", handoffs=[h], store=store, cache=cache)
    pkg2 = build_agent_context(agent_id="ml", task="train classifier on churn_clean.csv", task_id="t_pipe", handoffs=[h], store=store, cache=cache)
    results.append(("build_agent_context validates & caches", pkg1.validation_passed and not pkg1.cache_hit and pkg2.cache_hit))
    store.add_task_memory("t_pipe", "artifacts", "feature_list.json generated")
    pkg3 = build_agent_context(agent_id="ml", task="train classifier on churn_clean.csv", task_id="t_pipe", handoffs=[h], store=store, cache=cache)
    results.append(("version-aware cache invalidation on store mutation", not pkg3.cache_hit))

    # 6. Intelligent context expansion without full rebuild
    store.add_task_memory("t_pipe", "tool_results", "ROC-AUC baseline=0.842 on holdout split.")
    expanded = expand_agent_context(pkg3, ContextExpansionRequest(task_id="t_pipe", agent_id="ml", missing_info="ROC-AUC baseline", categories=["tool_results"]), store=store)
    results.append(("targeted context expansion adds missing info", "0.842" in expanded.rendered_context and expanded.compressed_tokens >= pkg3.compressed_tokens))

    # 7. FastAPI monitoring endpoints
    client = TestClient(app)
    r_prof = client.get("/cie/profiles")
    r_met = client.get("/cie/metrics")
    results.append(("GET /cie/profiles returns 200", r_prof.status_code == 200 and "code" in r_prof.json().get("profiles", {})))
    results.append(("GET /cie/metrics returns 200 with compression ratio", r_met.status_code == 200 and "context_compression_ratio" in r_met.json()))

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
