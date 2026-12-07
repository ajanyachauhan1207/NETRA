"""Phase 4 Multi-Task Neural Decision Network in PyTorch with masked regression losses."""

import json
from pathlib import Path
import time
from typing import Any

import numpy as np
import torch
import torch.nn as nn

from core.neural_router import CANONICAL_ORDER
from nic.encoders.semantic_encoder import SemanticEncoder, get_semantic_encoder

TIERS: tuple[str, ...] = ("fast", "balanced", "pro")
SEARCH_MODES: tuple[str, ...] = ("none", "targeted", "deep")
EXEC_MODES: tuple[str, ...] = ("direct", "single_agent", "multi_agent")
COMPLEXITIES: tuple[str, ...] = ("low", "medium", "high")


def _derive_search_mode(r: dict[str, Any]) -> str:
    if not int(r.get("needs_search", 0)):
        return "none"
    return "deep" if r.get("complexity") == "high" else "targeted"


def _derive_exec_mode(r: dict[str, Any]) -> str:
    if len(r.get("agents") or []) > 1:
        return "multi_agent"
    if r.get("complexity") == "low" and not int(r.get("needs_search", 0)):
        return "direct"
    return "single_agent"


class MultiTaskNICNet(nn.Module):
    """Shared representation trunk with 10 classification, multi-label & regression heads."""

    def __init__(self, in_dim: int, num_intents: int, num_agents: int = len(CANONICAL_ORDER)) -> None:
        super().__init__()
        self.trunk = nn.Sequential(
            nn.Linear(in_dim, 128),
            nn.LayerNorm(128),
            nn.GELU(),
            nn.Dropout(0.15),
            nn.Linear(128, 96),
            nn.LayerNorm(96),
            nn.GELU(),
        )
        self.intent_head = nn.Linear(96, max(2, num_intents))
        self.agent_head = nn.Linear(96, num_agents)
        self.multi_agent_head = nn.Linear(96, num_agents)
        self.tier_head = nn.Linear(96, len(TIERS))
        self.search_head = nn.Linear(96, len(SEARCH_MODES))
        self.memory_head = nn.Linear(96, 1)
        self.exec_head = nn.Linear(96, len(EXEC_MODES))
        self.complexity_head = nn.Linear(96, len(COMPLEXITIES))
        self.latency_head = nn.Linear(96, 1)
        self.tokens_head = nn.Linear(96, 1)
        self.quality_head = nn.Linear(96, 1)

    def forward(self, x: torch.Tensor) -> dict[str, torch.Tensor]:
        h = self.trunk(x)
        return {
            "intent": self.intent_head(h),
            "agent": self.agent_head(h),
            "multi_agent": self.multi_agent_head(h),
            "tier": self.tier_head(h),
            "search": self.search_head(h),
            "memory": self.memory_head(h).squeeze(-1),
            "exec_mode": self.exec_head(h),
            "complexity": self.complexity_head(h),
            "latency": self.latency_head(h).squeeze(-1),
            "tokens": self.tokens_head(h).squeeze(-1),
            "quality": torch.sigmoid(self.quality_head(h).squeeze(-1)),
        }


def masked_smooth_l1(pred: torch.Tensor, target: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
    """Compute SmoothL1Loss only over valid (unmasked) labels."""
    if mask.sum() == 0:
        return pred.sum() * 0.0
    loss_fn = nn.SmoothL1Loss(reduction="none")
    per_item = loss_fn(pred, target) * mask
    return per_item.sum() / mask.sum().clamp(min=1.0)


class FocalLoss(nn.Module):
    """Multi-class Focal Loss with optional smoothed class weights."""

    def __init__(self, gamma: float = 1.5, weight: torch.Tensor | None = None) -> None:
        super().__init__()
        self.gamma = gamma
        self.weight = weight

    def forward(self, logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        ce = nn.functional.cross_entropy(logits, targets, weight=self.weight, reduction="none")
        pt = torch.exp(-ce)
        return (((1.0 - pt) ** self.gamma) * ce).mean()


def _smoothed_class_weights(targets: torch.Tensor, num_classes: int, device: torch.device) -> torch.Tensor:
    counts = torch.bincount(targets, minlength=num_classes).float().clamp(min=1.0)
    total = float(targets.numel())
    raw = torch.sqrt(total / (num_classes * counts))
    normed = raw / raw.mean().clamp(min=1e-6)
    return normed.clamp(min=0.5, max=2.5).to(device)


def _multi_pos_weight(multi_y: torch.Tensor, device: torch.device) -> torch.Tensor:
    pos = multi_y.sum(dim=0).clamp(min=1.0)
    neg = (multi_y.shape[0] - pos).clamp(min=1.0)
    return torch.sqrt(neg / pos).clamp(min=1.0, max=4.0).to(device)


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _encode_targets(
    rows: list[dict[str, Any]],
    intent_vocab: list[str],
    device: torch.device,
) -> dict[str, torch.Tensor]:
    intent_idx = {k: i for i, k in enumerate(intent_vocab)}
    agent_idx = {k: i for i, k in enumerate(CANONICAL_ORDER)}
    tier_idx = {k: i for i, k in enumerate(TIERS)}
    srch_idx = {k: i for i, k in enumerate(SEARCH_MODES)}
    exec_idx = {k: i for i, k in enumerate(EXEC_MODES)}
    comp_idx = {k: i for i, k in enumerate(COMPLEXITIES)}

    multi_y = np.zeros((len(rows), len(CANONICAL_ORDER)), dtype=np.float32)
    lat_y = np.zeros(len(rows), dtype=np.float32)
    lat_m = np.zeros(len(rows), dtype=np.float32)
    tok_y = np.zeros(len(rows), dtype=np.float32)
    tok_m = np.zeros(len(rows), dtype=np.float32)
    qual_y = np.zeros(len(rows), dtype=np.float32)
    qual_m = np.zeros(len(rows), dtype=np.float32)

    for i, r in enumerate(rows):
        for ag in r.get("agents") or [r["agent"]]:
            if ag in agent_idx:
                multi_y[i, agent_idx[ag]] = 1.0
        if r.get("latency_ms") is not None and float(r["latency_ms"]) > 0:
            lat_y[i] = float(np.log1p(float(r["latency_ms"])))
            lat_m[i] = 1.0
        if r.get("tokens") is not None and float(r["tokens"]) > 0:
            tok_y[i] = float(np.log1p(float(r["tokens"])))
            tok_m[i] = 1.0
        if r.get("quality_score") is not None:
            qual_y[i] = float(r["quality_score"])
            qual_m[i] = 1.0

    return {
        "intent": torch.tensor([intent_idx.get(r["intent"], 0) for r in rows], dtype=torch.long, device=device),
        "agent": torch.tensor([agent_idx[r["agent"]] for r in rows], dtype=torch.long, device=device),
        "multi_agent": torch.tensor(multi_y, dtype=torch.float32, device=device),
        "tier": torch.tensor([tier_idx.get(r["tier"], 1) for r in rows], dtype=torch.long, device=device),
        "search": torch.tensor([srch_idx[_derive_search_mode(r)] for r in rows], dtype=torch.long, device=device),
        "memory": torch.tensor([float(r.get("needs_memory", 0)) for r in rows], dtype=torch.float32, device=device),
        "exec_mode": torch.tensor([exec_idx[_derive_exec_mode(r)] for r in rows], dtype=torch.long, device=device),
        "complexity": torch.tensor([comp_idx.get(r["complexity"], 1) for r in rows], dtype=torch.long, device=device),
        "latency": torch.tensor(lat_y, dtype=torch.float32, device=device),
        "latency_mask": torch.tensor(lat_m, dtype=torch.float32, device=device),
        "tokens": torch.tensor(tok_y, dtype=torch.float32, device=device),
        "tokens_mask": torch.tensor(tok_m, dtype=torch.float32, device=device),
        "quality": torch.tensor(qual_y, dtype=torch.float32, device=device),
        "quality_mask": torch.tensor(qual_m, dtype=torch.float32, device=device),
    }


def _compute_loss(
    out: dict[str, torch.Tensor],
    y: dict[str, torch.Tensor],
    loss_mode: str = "weighted_ce",
    class_weights: dict[str, torch.Tensor] | None = None,
    multi_pw: torch.Tensor | None = None,
) -> torch.Tensor:
    if loss_mode == "focal" and class_weights is not None:
        ce_ag = FocalLoss(1.5, class_weights.get("agent"))
        ce_in = FocalLoss(1.5, class_weights.get("intent"))
        ce_tr = FocalLoss(1.5, class_weights.get("tier"))
        ce_sr = FocalLoss(1.5, class_weights.get("search"))
        ce_ex = FocalLoss(1.5, class_weights.get("exec_mode"))
        ce_cp = FocalLoss(1.5, class_weights.get("complexity"))
    elif loss_mode == "weighted_ce" and class_weights is not None:
        ce_ag = nn.CrossEntropyLoss(weight=class_weights.get("agent"))
        ce_in = nn.CrossEntropyLoss(weight=class_weights.get("intent"))
        ce_tr = nn.CrossEntropyLoss(weight=class_weights.get("tier"))
        ce_sr = nn.CrossEntropyLoss(weight=class_weights.get("search"))
        ce_ex = nn.CrossEntropyLoss(weight=class_weights.get("exec_mode"))
        ce_cp = nn.CrossEntropyLoss(weight=class_weights.get("complexity"))
    else:
        ce_ag = ce_in = ce_tr = ce_sr = ce_ex = ce_cp = nn.CrossEntropyLoss()

    bce_multi = nn.BCEWithLogitsLoss(pos_weight=multi_pw) if (loss_mode != "unweighted" and multi_pw is not None) else nn.BCEWithLogitsLoss()
    bce = nn.BCEWithLogitsLoss()
    return (
        1.2 * ce_ag(out["agent"], y["agent"])
        + 0.7 * ce_in(out["intent"], y["intent"])
        + 0.9 * bce_multi(out["multi_agent"], y["multi_agent"])
        + 0.8 * ce_tr(out["tier"], y["tier"])
        + 0.8 * ce_sr(out["search"], y["search"])
        + 0.5 * bce(out["memory"], y["memory"])
        + 0.6 * ce_ex(out["exec_mode"], y["exec_mode"])
        + 0.7 * ce_cp(out["complexity"], y["complexity"])
        + 0.3 * masked_smooth_l1(out["latency"], y["latency"], y["latency_mask"])
        + 0.3 * masked_smooth_l1(out["tokens"], y["tokens"], y["tokens_mask"])
        + 0.3 * masked_smooth_l1(out["quality"], y["quality"], y["quality_mask"])
    )


def train_and_evaluate_multitask(
    datasets_dir: Path = Path("datasets"),
    artifacts_dir: Path = Path("model_artifacts"),
    encoder: SemanticEncoder | None = None,
    epochs: int = 120,
    patience: int = 18,
    loss_mode: str = "weighted_ce",
    save_checkpoint: bool = True,
) -> dict[str, Any]:
    """Train MultiTaskNICNet with AdamW + early stopping and evaluate on held-out test split."""
    from sklearn.metrics import accuracy_score, f1_score

    torch.manual_seed(42)
    enc = encoder or get_semantic_encoder()
    device = torch.device("cuda" if torch.cuda.is_available() and enc.device == "cuda" else "cpu")

    train_rows = _load_jsonl(datasets_dir / "processed" / "train.jsonl")
    val_rows = _load_jsonl(datasets_dir / "processed" / "val.jsonl")
    test_rows = _load_jsonl(datasets_dir / "processed" / "test.jsonl")
    intent_vocab = sorted({r["intent"] for r in train_rows + val_rows + test_rows})

    X_tr_np, meta = enc.encode_fused([r["task"] for r in train_rows])
    X_val_np, _ = enc.encode_fused([r["task"] for r in val_rows])
    X_te_np, _ = enc.encode_fused([r["task"] for r in test_rows])

    X_tr = torch.tensor(X_tr_np, dtype=torch.float32, device=device)
    X_val = torch.tensor(X_val_np, dtype=torch.float32, device=device)
    X_te = torch.tensor(X_te_np, dtype=torch.float32, device=device)

    y_tr = _encode_targets(train_rows, intent_vocab, device)
    y_val = _encode_targets(val_rows, intent_vocab, device)
    y_te = _encode_targets(test_rows, intent_vocab, device)

    class_weights = {
        "agent": _smoothed_class_weights(y_tr["agent"], len(CANONICAL_ORDER), device),
        "intent": _smoothed_class_weights(y_tr["intent"], max(2, len(intent_vocab)), device),
        "tier": _smoothed_class_weights(y_tr["tier"], len(TIERS), device),
        "search": _smoothed_class_weights(y_tr["search"], len(SEARCH_MODES), device),
        "exec_mode": _smoothed_class_weights(y_tr["exec_mode"], len(EXEC_MODES), device),
        "complexity": _smoothed_class_weights(y_tr["complexity"], len(COMPLEXITIES), device),
    }
    multi_pw = _multi_pos_weight(y_tr["multi_agent"], device)

    model = MultiTaskNICNet(in_dim=X_tr.shape[1], num_intents=len(intent_vocab)).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-2)

    best_val_loss = float("inf")
    best_state = None
    stale = 0

    t_fit0 = time.perf_counter()
    for _ in range(epochs):
        model.train()
        opt.zero_grad()
        loss = _compute_loss(model(X_tr), y_tr, loss_mode=loss_mode, class_weights=class_weights, multi_pw=multi_pw)
        loss.backward()
        opt.step()

        model.eval()
        with torch.no_grad():
            v_loss = float(_compute_loss(model(X_val), y_val, loss_mode=loss_mode, class_weights=class_weights, multi_pw=multi_pw).item())
        if v_loss < best_val_loss - 1e-4:
            best_val_loss = v_loss
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            stale = 0
        else:
            stale += 1
            if stale >= patience:
                break
    fit_ms = round((time.perf_counter() - t_fit0) * 1000.0, 2)

    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()

    def _eval_split(X: torch.Tensor, y: dict[str, torch.Tensor], rows: list[dict[str, Any]]) -> dict[str, Any]:
        t0 = time.perf_counter()
        with torch.no_grad():
            out = model(X)
        ms_per = round(((time.perf_counter() - t0) * 1000.0) / max(1, len(rows)), 4)
        pred_ag = out["agent"].argmax(dim=-1).cpu().numpy()
        true_ag = y["agent"].cpu().numpy()
        pred_in = out["intent"].argmax(dim=-1).cpu().numpy()
        true_in = y["intent"].cpu().numpy()
        pred_tier = out["tier"].argmax(dim=-1).cpu().numpy()
        true_tier = y["tier"].cpu().numpy()
        pred_srch = out["search"].argmax(dim=-1).cpu().numpy()
        true_srch = y["search"].cpu().numpy()
        pred_comp = out["complexity"].argmax(dim=-1).cpu().numpy()
        true_comp = y["complexity"].cpu().numpy()
        pred_exec = out["exec_mode"].argmax(dim=-1).cpu().numpy()
        true_exec = y["exec_mode"].cpu().numpy()
        pred_multi = (torch.sigmoid(out["multi_agent"]) >= 0.5).int().cpu().numpy()
        true_multi = y["multi_agent"].int().cpu().numpy()
        return {
            "samples": len(rows),
            "forward_ms_per_sample": ms_per,
            "agent_accuracy": round(float(accuracy_score(true_ag, pred_ag)), 4),
            "agent_macro_f1": round(float(f1_score(true_ag, pred_ag, average="macro", zero_division=0)), 4),
            "intent_accuracy": round(float(accuracy_score(true_in, pred_in)), 4),
            "multi_agent_micro_f1": round(float(f1_score(true_multi, pred_multi, average="micro", zero_division=0)), 4),
            "tier_accuracy": round(float(accuracy_score(true_tier, pred_tier)), 4),
            "search_accuracy": round(float(accuracy_score(true_srch, pred_srch)), 4),
            "exec_mode_accuracy": round(float(accuracy_score(true_exec, pred_exec)), 4),
            "complexity_accuracy": round(float(accuracy_score(true_comp, pred_comp)), 4),
        }

    val_metrics = _eval_split(X_val, y_val, val_rows)
    test_metrics = _eval_split(X_te, y_te, test_rows)

    ckpt_path = artifacts_dir / "nic_multitask.pt"
    if save_checkpoint:
        artifacts_dir.mkdir(parents=True, exist_ok=True)
        torch.save(
            {
                "state_dict": model.state_dict(),
                "in_dim": int(X_tr.shape[1]),
                "intent_vocab": intent_vocab,
                "encoder_backend": meta["backend"],
                "model_name": enc.model_name,
                "loss_mode": loss_mode,
            },
            ckpt_path,
        )

    report = {
        "loss_mode": loss_mode,
        "backend": meta["backend"],
        "device": str(device),
        "fit_ms": fit_ms,
        "best_val_loss": round(best_val_loss, 4),
        "val": val_metrics,
        "test": test_metrics,
        "checkpoint": str(ckpt_path),
    }
    if save_checkpoint:
        eval_dir = datasets_dir / "evaluation"
        eval_dir.mkdir(parents=True, exist_ok=True)
        (eval_dir / "phase4_multitask.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def run_imbalance_ablation(
    datasets_dir: Path = Path("datasets"),
    artifacts_dir: Path = Path("model_artifacts"),
    encoder: SemanticEncoder | None = None,
) -> dict[str, Any]:
    """Compare unweighted vs weighted_ce vs focal loss and promote the best val model."""
    enc = encoder or get_semantic_encoder()
    results = {}
    best_mode = "weighted_ce"
    best_score = -1.0
    for mode in ("unweighted", "weighted_ce", "focal"):
        rep = train_and_evaluate_multitask(
            datasets_dir=datasets_dir,
            artifacts_dir=artifacts_dir,
            encoder=enc,
            loss_mode=mode,
            save_checkpoint=False,
        )
        results[mode] = rep
        v = rep["val"]
        score = v["agent_macro_f1"] + 0.3 * v["multi_agent_micro_f1"] + 0.3 * v["tier_accuracy"]
        if score > best_score:
            best_score = score
            best_mode = mode

    winner = train_and_evaluate_multitask(
        datasets_dir=datasets_dir,
        artifacts_dir=artifacts_dir,
        encoder=enc,
        loss_mode=best_mode,
        save_checkpoint=True,
    )
    out = {"selected_loss_mode": best_mode, "ablation": results, "winner": winner}
    eval_dir = datasets_dir / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)
    (eval_dir / "nic2_phase2_ablation.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


def predict_multitask(
    task: str,
    ckpt_path: Path = Path("model_artifacts") / "nic_multitask.pt",
    encoder: SemanticEncoder | None = None,
) -> dict[str, Any]:
    """Load saved MultiTaskNICNet checkpoint and run 10-task inference on a task string."""
    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=True)
    enc = encoder or get_semantic_encoder()
    X_np, enc_meta = enc.encode_fused([task])
    model = MultiTaskNICNet(in_dim=ckpt["in_dim"], num_intents=len(ckpt["intent_vocab"]))
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    with torch.no_grad():
        out = model(torch.tensor(X_np, dtype=torch.float32))
    ag_probs = torch.softmax(out["agent"][0], dim=-1)
    ag_idx = int(ag_probs.argmax().item())
    multi_probs = torch.sigmoid(out["multi_agent"][0]).numpy()
    multi_agents = [CANONICAL_ORDER[i] for i, p in enumerate(multi_probs) if p >= 0.5]
    if not multi_agents:
        multi_agents = [CANONICAL_ORDER[ag_idx]]
    return {
        "intent": ckpt["intent_vocab"][int(out["intent"][0].argmax().item())],
        "agent": CANONICAL_ORDER[ag_idx],
        "agent_probs": [round(float(p), 4) for p in ag_probs.numpy()],
        "confidence": round(float(ag_probs[ag_idx].item()), 4),
        "agents": multi_agents,
        "model_tier": TIERS[int(out["tier"][0].argmax().item())],
        "search_strategy": SEARCH_MODES[int(out["search"][0].argmax().item())],
        "needs_memory": float(torch.sigmoid(out["memory"][0]).item()) >= 0.5,
        "execution_mode": EXEC_MODES[int(out["exec_mode"][0].argmax().item())],
        "complexity": COMPLEXITIES[int(out["complexity"][0].argmax().item())],
        "predicted_latency_ms": round(float(np.expm1(max(0.0, float(out["latency"][0].item())))), 2),
        "predicted_tokens": int(round(float(np.expm1(max(0.0, float(out["tokens"][0].item())))))),
        "expected_quality": round(float(out["quality"][0].item()), 4),
        "encode_ms": enc_meta["encode_ms"],
    }
