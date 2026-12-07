"""Phase 7 Adaptive Decision Engine: Constrained LinUCB contextual bandit."""

import json
from pathlib import Path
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
