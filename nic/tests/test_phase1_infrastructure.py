"""Phase 1 NIC infrastructure tests."""

import os
import tempfile
from pathlib import Path

from nic.config import NICConfig, RewardWeights, get_nic_config, reload_nic_config
from nic.decision import NICRecommendation, NICRequest
from nic.serving import NICServingAdapter
from nic.telemetry import shadow_summary


def main() -> None:
    results: list[tuple[str, bool]] = []

    # 1. Config defaults and env reload
    os.environ["NETRA_NIC_MODE"] = "assisted"
    cfg = reload_nic_config()
    results.append(("config reads NETRA_NIC_MODE=assisted", cfg.deployment_mode == "assisted"))
    os.environ.pop("NETRA_NIC_MODE", None)
    cfg_default = reload_nic_config()
    results.append(("default deployment_mode is shadow", cfg_default.deployment_mode == "shadow"))

    # 2. RewardWeights validation
    bad_weights = False
    try:
        RewardWeights(quality=-0.1)
    except ValueError:
        bad_weights = True
    results.append(("RewardWeights rejects negative weight", bad_weights))

    # 3. Adapter recommend() in shadow mode writes shadow log & returns valid schema
    with tempfile.TemporaryDirectory() as tmp:
        shadow_path = Path(tmp) / "nic_shadow.jsonl"
        adapter = NICServingAdapter(
            NICConfig(deployment_mode="shadow", shadow_log_path=shadow_path)
        )
        rec = adapter.recommend(NICRequest(task="scan the repository for leaked API keys"))
        results.append(("recommend returns NICRecommendation", isinstance(rec, NICRecommendation)))
        results.append(("security task recommends security agent", "security" in rec.agents))
        results.append(("shadow log created", shadow_path.is_file() and shadow_path.stat().st_size > 0))
        results.append(("uncertainty marks baseline_estimate=True", rec.uncertainty.get("baseline_estimate") is True))

        # 4. Explicit overrides respected
        rec_override = adapter.recommend(
            NICRequest(task="hello", explicit_agent="code", explicit_tier="pro", depth="detailed")
        )
        results.append(("explicit agent & tier respected", rec_override.agents == ["code"] and rec_override.model_tier == "pro"))

        # 5. Shadow summary reports agreement
        ss = shadow_summary()
        results.append(("shadow_summary reports >= 2 records", ss["count"] >= 2 and ss["agent_agreement"] >= 0.5))

    # Restore default config
    _ = get_nic_config()

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
