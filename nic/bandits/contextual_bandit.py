"""Phase 7 Adaptive Decision Engine: Constrained LinUCB contextual bandit."""

import json
from pathlib import Path
import time
from typing import Any

import numpy as np

from nic.config import RewardWeights, get_nic_config

EXECUTION_ARMS: tuple[tuple[str, str], ...] = (
    ("fast", "none"),
    ("fast", "targeted"),
    ("balanced", "none"),
    ("balanced", "targeted"),
    ("pro", "targeted"),
    ("pro", "deep"),
)


def compute_reward(
    *,
    quality: float,
    latency_ms: float,
    tokens: int,
    failed: bool,
    weights: RewardWeights | None = None,
) -> float:
    """Compute R = wq*Quality - wl*Latency_norm - wc*Cost_norm - wf*Failure."""
    w = weights or get_nic_config().reward_weights
    lat_norm = min(1.0, max(0.0, float(latency_ms) / 5000.0))
    cost_norm = min(1.0, max(0.0, float(tokens) / 3000.0))
    fail_val = 1.0 if failed else 0.0
    r = (w.quality * float(quality)) - (w.latency * lat_norm) - (w.cost * cost_norm) - (w.failure * fail_val)
    return round(float(r), 4)


def allowed_arms(
    *,
    complexity: str = "medium",
    requires_search: bool = False,
) -> list[tuple[str, str]]:
    """Enforce hard quality & retrieval constraints before bandit arm selection."""
    arms = list(EXECUTION_ARMS)
    if complexity == "high":
        # Never sacrifice quality on high-complexity tasks by routing to fast
        arms = [a for a in arms if a[0] != "fast"]
    if requires_search:
        arms = [a for a in arms if a[1] != "none"]
    return arms or [("balanced", "targeted")]


class ConstrainedLinUCB:
    """Disjoint LinUCB contextual bandit constrained by hard safety/quality policies."""

    def __init__(self, context_dim: int = 6, alpha: float = 1.0, l2_reg: float = 1.0) -> None:
        self.context_dim = context_dim
        self.alpha = alpha
        self.l2_reg = l2_reg
        self._A: dict[str, np.ndarray] = {}
        self._b: dict[str, np.ndarray] = {}
        self._counts: dict[str, int] = {}
        for tier, srch in EXECUTION_ARMS:
            key = f"{tier}:{srch}"
            self._A[key] = np.eye(context_dim, dtype=np.float64) * l2_reg
            self._b[key] = np.zeros(context_dim, dtype=np.float64)
            self._counts[key] = 0

    @staticmethod
    def build_context(
        *,
        complexity: str,
        needs_search: bool,
        needs_memory: bool,
        char_len: int,
        confidence: float,
    ) -> np.ndarray:
        return np.array(
            [
                1.0 if complexity == "low" else 0.0,
                1.0 if complexity == "medium" else 0.0,
                1.0 if complexity == "high" else 0.0,
                1.0 if needs_search else 0.0,
                1.0 if needs_memory else 0.0,
                min(1.0, float(char_len) / 200.0) * float(confidence),
            ],
            dtype=np.float64,
        )

    def select_arm(
        self,
        context: np.ndarray,
        *,
        complexity: str = "medium",
        requires_search: bool = False,
        shadow_only: bool = True,
    ) -> dict[str, Any]:
        """Select highest-UCB arm among hard-constrained valid strategies."""
        x = context.reshape(-1).astype(np.float64)
        valid = allowed_arms(complexity=complexity, requires_search=requires_search)
        scores: dict[str, float] = {}
        best_arm = valid[0]
        best_ucb = -1e9

        for tier, srch in valid:
            key = f"{tier}:{srch}"
            if self._counts[key] < 2:
                best_arm = (tier, srch)
                scores[key] = 1.0
                break
            A_inv = np.linalg.inv(self._A[key])
            theta = A_inv @ self._b[key]
            mean = float(theta @ x)
            unc = self.alpha * float(np.sqrt(max(0.0, float(x @ A_inv @ x))))
            ucb = mean + unc
            scores[key] = round(ucb, 4)
            if ucb > best_ucb:
                best_ucb = ucb
                best_arm = (tier, srch)

        return {
            "recommended_tier": best_arm[0],
            "recommended_search": best_arm[1],
            "arm_key": f"{best_arm[0]}:{best_arm[1]}",
            "ucb_scores": scores,
            "constrained_arms": [f"{t}:{s}" for t, s in valid],
            "shadow_only": shadow_only,
        }

    def update(self, arm_key: str, context: np.ndarray, reward: float) -> None:
        if arm_key not in self._A:
            return
        x = context.reshape(-1).astype(np.float64)
        self._A[arm_key] += np.outer(x, x)
        self._b[arm_key] += float(reward) * x
        self._counts[arm_key] += 1


def evaluate_offline_bandit(
    datasets_dir: Path = Path("datasets"),
    artifacts_dir: Path = Path("model_artifacts"),
    episodes: int = 350,
) -> dict[str, Any]:
    """Run reproducible offline evaluation comparing ConstrainedLinUCB vs static baseline."""
    import joblib

    rng = np.random.default_rng(42)
    bandit = ConstrainedLinUCB(context_dim=6, alpha=0.20, l2_reg=0.1)
    bandit_rewards: list[float] = []
    static_rewards: list[float] = []

    def _sim_outcome(tier: str, srch: str, comp: str, req_srch: bool) -> float:
        # Realistic reward model: pro excels on high complexity, fast excels on low complexity
        if comp == "low":
            q = 0.92 if tier == "fast" else (0.94 if tier == "balanced" else 0.95)
        elif comp == "high":
            q = 0.62 if tier == "fast" else (0.84 if tier == "balanced" else 0.95)
        else:
            q = 0.80 if tier == "fast" else (0.91 if tier == "balanced" else 0.94)
        if req_srch and srch == "none":
            q -= 0.25
        lat = {"fast": 550.0, "balanced": 1150.0, "pro": 2400.0}[tier] + {"none": 0.0, "targeted": 420.0, "deep": 950.0}[srch]
        tok = {"fast": 220, "balanced": 540, "pro": 1200}[tier]
        return compute_reward(quality=q, latency_ms=lat, tokens=tok, failed=False)

    for _ in range(episodes):
        comp = str(rng.choice(["low", "medium", "high"], p=[0.35, 0.35, 0.30]))
        req_srch = bool(rng.random() < 0.45)
        ctx = ConstrainedLinUCB.build_context(
            complexity=comp,
            needs_search=req_srch,
            needs_memory=bool(rng.random() < 0.3),
            char_len=int(rng.integers(20, 180)),
            confidence=0.85,
        )
        pick = bandit.select_arm(ctx, complexity=comp, requires_search=req_srch, shadow_only=True)
        r_b = _sim_outcome(pick["recommended_tier"], pick["recommended_search"], comp, req_srch)
        bandit.update(pick["arm_key"], ctx, r_b)
        bandit_rewards.append(r_b)
        static_rewards.append(_sim_outcome("balanced", "targeted", comp, req_srch))

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({"A": bandit._A, "b": bandit._b, "counts": bandit._counts, "alpha": bandit.alpha}, artifacts_dir / "nic_linucb.joblib")

    report = {
        "episodes": episodes,
        "linucb_avg_reward": round(float(np.mean(bandit_rewards)), 4),
        "linucb_last50_avg_reward": round(float(np.mean(bandit_rewards[-50:])), 4),
        "static_balanced_avg_reward": round(float(np.mean(static_rewards)), 4),
        "arm_counts": dict(bandit._counts),
    }
    eval_dir = datasets_dir / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)
    (eval_dir / "phase7_bandit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def _bandit_manifest_path(artifacts_dir: Path) -> Path:
    return artifacts_dir / "bandit_versions" / "manifest.json"


def _load_bandit_manifest(artifacts_dir: Path) -> dict[str, Any]:
    mp = _bandit_manifest_path(artifacts_dir)
    if mp.is_file():
        try:
            return json.loads(mp.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"active_version": None, "versions": []}


def save_policy_version(
    bandit: ConstrainedLinUCB,
    artifacts_dir: Path = Path("model_artifacts"),
    note: str = "offline_update",
) -> dict[str, Any]:
    """Save a versioned LinUCB policy snapshot and promote it to nic_linucb.joblib."""
    import joblib

    vdir = artifacts_dir / "bandit_versions"
    vdir.mkdir(parents=True, exist_ok=True)
    manifest = _load_bandit_manifest(artifacts_dir)
    ver = f"v{len(manifest['versions']) + 1}"
    ver_path = vdir / f"linucb_{ver}.joblib"
    payload = {"version": ver, "A": bandit._A, "b": bandit._b, "counts": bandit._counts, "alpha": bandit.alpha}
    joblib.dump(payload, ver_path)
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(payload, artifacts_dir / "nic_linucb.joblib")

    entry = {
        "version": ver,
        "path": str(ver_path),
        "total_updates": sum(bandit._counts.values()),
        "note": note,
        "created_at": round(time.time(), 2),
    }
    manifest["versions"].append(entry)
    manifest["active_version"] = ver
    _bandit_manifest_path(artifacts_dir).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return entry


def rollback_policy(
    version: str | None = None,
    artifacts_dir: Path = Path("model_artifacts"),
) -> dict[str, Any]:
    """Roll back nic_linucb.joblib to a prior saved policy version."""
    import joblib

    manifest = _load_bandit_manifest(artifacts_dir)
    versions = manifest.get("versions") or []
    if not versions:
        raise ValueError("No saved bandit policy versions available.")
    if version:
        target = next((v for v in versions if v["version"] == version), None)
    else:
        active = manifest.get("active_version")
        prior = [v for v in versions if v["version"] != active]
        target = prior[-1] if prior else versions[-1]
    if target is None or not Path(target["path"]).is_file():
        raise ValueError(f"Bandit policy version not found: {version}")
    payload = joblib.load(target["path"])
    joblib.dump(payload, artifacts_dir / "nic_linucb.joblib")
    manifest["active_version"] = target["version"]
    _bandit_manifest_path(artifacts_dir).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"rolled_back_to": target["version"], "total_updates": target.get("total_updates", 0)}


def learn_from_validated_outcomes(
    outcomes_path: Path = Path("logs") / "routing_outcomes.jsonl",
    artifacts_dir: Path = Path("model_artifacts"),
) -> dict[str, Any]:
    """Offline batch update of ConstrainedLinUCB using only verified completed outcomes."""
    import joblib

    bandit = ConstrainedLinUCB(context_dim=6, alpha=0.20, l2_reg=0.1)
    active_path = artifacts_dir / "nic_linucb.joblib"
    if active_path.is_file():
        data = joblib.load(active_path)
        bandit._A = data.get("A", bandit._A)
        bandit._b = data.get("b", bandit._b)
        bandit._counts = data.get("counts", bandit._counts)

    if not outcomes_path.is_file():
        return {"updated": 0, "rejected": 0, "reason": "no_outcomes_file"}

    updated = rejected = 0
    for line in outcomes_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            rejected += 1
            continue
        tier = str(rec.get("selected_model") or "")
        q = rec.get("quality_score")
        if (
            rec.get("status") != "completed"
            or int(rec.get("retries") or 0) > 0
            or tier not in ("fast", "balanced", "pro")
            or (q is not None and float(q) < 0.7)
        ):
            rejected += 1
            continue
        srch = "targeted" if float(rec.get("search_ms") or 0.0) > 0 else "none"
        arm_key = f"{tier}:{srch}"
        if arm_key not in bandit._A:
            arm_key = f"{tier}:targeted"
        if arm_key not in bandit._A:
            rejected += 1
            continue
        comp = "high" if tier == "pro" else ("low" if tier == "fast" else "medium")
        ctx = ConstrainedLinUCB.build_context(
            complexity=comp,
            needs_search=(srch != "none"),
            needs_memory=False,
            char_len=len(str(rec.get("task") or "")),
            confidence=float(rec.get("confidence") or 0.75),
        )
        rew = compute_reward(
            quality=float(q) if q is not None else 0.85,
            latency_ms=float(rec.get("total_latency_ms") or 1000.0),
            tokens=int(rec.get("tokens") or 400),
            failed=False,
        )
        bandit.update(arm_key, ctx, rew)
        updated += 1

    if updated > 0:
        ver_info = save_policy_version(bandit, artifacts_dir=artifacts_dir, note=f"validated_outcomes:{updated}")
        return {"updated": updated, "rejected": rejected, "version": ver_info["version"]}
    return {"updated": 0, "rejected": rejected}
