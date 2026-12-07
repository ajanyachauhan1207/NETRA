"""NIC configuration management."""

from dataclasses import dataclass, field, replace
import os
from pathlib import Path
import threading
from typing import Literal

DeploymentMode = Literal["shadow", "assisted", "active"]
_CFG_LOCK = threading.Lock()


@dataclass(frozen=True)
class ConfidenceThresholds:
    high: float = 0.70
    medium: float = 0.45
    ood_entropy_limit: float = 1.75


@dataclass(frozen=True)
class RewardWeights:
    quality: float = 1.0
    latency: float = 0.25
    cost: float = 0.20
    failure: float = 1.0

    def __post_init__(self) -> None:
        if self.quality < 0 or self.latency < 0 or self.cost < 0 or self.failure < 0:
            raise ValueError("Reward weights must be non-negative.")


@dataclass(frozen=True)
class NICConfig:
    deployment_mode: DeploymentMode = "shadow"
    encoder_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    device: str = "cpu"
    artifacts_dir: Path = Path("model_artifacts")
    datasets_dir: Path = Path("datasets")
    shadow_log_path: Path = Path("logs") / "nic_shadow.jsonl"
    thresholds: ConfidenceThresholds = field(default_factory=ConfidenceThresholds)
    reward_weights: RewardWeights = field(default_factory=RewardWeights)
    active_allowed_decisions: tuple[str, ...] = ("search_strategy", "model_tier")


_CONFIG: NICConfig | None = None


def _parse_mode(raw: str | None) -> DeploymentMode:
    val = (raw or "shadow").strip().lower()
    if val in ("shadow", "assisted", "active"):
        return val  # type: ignore[return-value]
    return "shadow"


def reload_nic_config() -> NICConfig:
    """Reload NIC configuration from environment variables."""
    global _CONFIG
    _CONFIG = NICConfig(
        deployment_mode=_parse_mode(os.getenv("NETRA_NIC_MODE")),
        encoder_name=os.getenv("NETRA_NIC_ENCODER", "sentence-transformers/all-MiniLM-L6-v2"),
        device=os.getenv("NETRA_NIC_DEVICE", "cpu"),
    )
    return _CONFIG


def get_nic_config() -> NICConfig:
    """Return cached NIC configuration."""
    if _CONFIG is None:
        return reload_nic_config()
    return _CONFIG


def set_deployment_mode(mode: DeploymentMode) -> NICConfig:
    """Safely switch NIC deployment mode at runtime (shadow | assisted | active)."""
    global _CONFIG
    parsed = _parse_mode(mode)
    with _CFG_LOCK:
        cur = get_nic_config()
        _CONFIG = replace(cur, deployment_mode=parsed)
        return _CONFIG
