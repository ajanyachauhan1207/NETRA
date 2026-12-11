"""Offline A/B benchmark: Legacy raw context concatenation vs CIE dynamic context routing."""

import time
from cie import ContextMemoryStore, build_agent_context, build_handoff
from cie.cache import ContextCacheManager
from cie.schemas import estimate_tokens


def run_benchmark() -> dict:
    # Simulate a realistic 4-step pipeline where each step produces ~3500 chars (~875 tokens) of verbose output
    verbose_step_outputs = [
        (
            "research",
            "Analyzed FastAPI security patterns. "
            + ("Background literature review paragraph on ASGI servers and middleware ordering. " * 28)
            + "Key finding: use OAuth2/API-key dependency injection and strict CSP headers. ",
            [],
        ),
        (
            "data",
            "Inspected transactions.csv (12450 rows, 18 columns). "
            + ("Detailed row-by-row null distribution log and column histogram commentary. " * 30)
            + "Saved transactions_clean.csv with 0 missing values and 3 engineered features.",
            ["transactions_clean.csv"],
        ),
        (
            "ml",
            "Trained LogisticRegression, RandomForest, and HistGradientBoosting on transactions_clean.csv. "
            + ("Epoch and fold-level verbose training trace output across 5 CV splits. " * 30)
            + "Best model saved to best_model.joblib (ROC-AUC=0.934, F1=0.881).",
            ["best_model.joblib"],
        ),
    ]
    next_step = ("deploy", "Write a Dockerfile and FastAPI /predict endpoint serving best_model.joblib")

    # Legacy baseline: verbatim concatenation of up to 6000 chars per earlier step
    t0 = time.perf_counter()
    legacy_ctx = ""
    for idx, (ag, ans, arts) in enumerate(verbose_step_outputs, 1):
        art_line = f"Artifacts produced: {arts}\n" if arts else ""
        legacy_ctx += f"\nStep {idx} ({ag}) [ok]:\n{art_line}{ans[:6000]}\n"
    legacy_prompt = f"{next_step[1]}\n\nResults from earlier steps:\n{legacy_ctx}"
    legacy_tokens = estimate_tokens(legacy_prompt)
    legacy_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    # CIE architecture: structured handoffs + build_agent_context
    t1 = time.perf_counter()
    store = ContextMemoryStore()
    cache = ContextCacheManager()
    handoffs = []
    for ag, ans, arts in verbose_step_outputs:
        if arts:
            store.add_task_memory("bench_1", "artifacts", f"Artifacts from {ag}: {', '.join(arts)}", source=ag)
        h = build_handoff(
            source_agent=ag,
            dest_agent=next_step[0],
            task_id="bench_1",
            status="ok",
            answer=ans,
            artifacts=arts,
        )
        handoffs.append(h)
        store.add_handoff(h)
    pkg = build_agent_context(
        agent_id=next_step[0],
        task=next_step[1],
        task_id="bench_1",
        handoffs=handoffs,
        store=store,
        cache=cache,
        use_cache=False,
    )
    cie_tokens = pkg.compressed_tokens
    cie_ms = round((time.perf_counter() - t1) * 1000.0, 3)

    critical_preserved = (
        "best_model.joblib" in pkg.rendered_context
        and "transactions_clean.csv" in pkg.rendered_context
    )
    reduction_pct = round((1.0 - (cie_tokens / max(1, legacy_tokens))) * 100.0, 2)
    return {
        "legacy_context_tokens": legacy_tokens,
        "cie_context_tokens": cie_tokens,
        "token_reduction_pct": reduction_pct,
        "legacy_build_ms": legacy_ms,
        "cie_build_ms": cie_ms,
        "critical_artifacts_preserved": critical_preserved,
        "validation_passed": pkg.validation_passed,
    }


if __name__ == "__main__":
    print(run_benchmark())
