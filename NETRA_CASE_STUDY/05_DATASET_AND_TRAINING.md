# 05 — Dataset Engineering & Model Training Pipeline

## 1. Data Sources & Provenance ([split_manifest.json](file:///d:/netra/datasets/evaluation/split_manifest.json))
The NIC 2.0 training pipeline ([nic/feedback/dataset_builder.py](file:///d:/netra/nic/feedback/dataset_builder.py)) aggregates four real/curated sources:
- `seed`: **84** curated seed prompts
- `workflow_seed`: **16** multi-step workflow prompts
- `curated_human`: **64** human-labeled expansion prompts (`datasets/curated/human_labeled_expansion.jsonl`)
- `runs_log`: **23** real observed execution logs (`logs/runs.jsonl`)

Total raw records: **211** → **24 exact/normalized duplicates removed** → **187 cleaned records** (`164` human-labeled, `23` real observed).

## 2. Leakage-Free Splitting Strategy
- **Train**: **112** samples (60%) — `datasets/processed/train.jsonl`
- **Validation**: **28** samples (15%) — `datasets/processed/val.jsonl`
- **Test**: **47** samples (25%) — `datasets/processed/test.jsonl`
- **Leakage Prevention**:
  1. Deduplication by normalized prompt text *before* splitting (`duplicates_removed = 24`) so identical or near-identical prompts never span train and test.
  2. Stratified splitting preserves class balance across all 7 agents (`research: 27`, `code: 32`, `data: 30`, `ml: 22`, `vision: 25`, `deploy: 26`, `security: 25`).
  3. **Post-hoc Temperature Scaling** and **OOD threshold fitting** run strictly on `val` (`28` samples), never on `test` (`47` samples).
  4. **PII/Secret Redaction**: `redact_text()` ([nic/feedback/dataset_builder.py:28](file:///d:/netra/nic/feedback/dataset_builder.py#L28)) scrubs API keys/tokens before persisting dataset rows.

## 3. Feature Engineering Pipeline
Every prompt $q$ is transformed by `SemanticEncoder.encode_fused(q)` ([nic/encoders/semantic_encoder.py](file:///d:/netra/nic/encoders/semantic_encoder.py)) into $x \in \mathbb{R}^{395}$:
$$x = [\,\text{MiniLM}(q) \in \mathbb{R}^{384} \;\Vert\; s(q) \in \mathbb{R}^{11}\,]$$
where $s(q)$ normalizes character length, word count, punctuation, clause delimiters, file extensions (`.py`, `.csv`, `.png`), and domain keywords (`ml`, `deploy`, `security`, `search`).

## 4. Training & Evaluation Results Summary

| Model | Test Accuracy | Test Macro-F1 | Latency / Sample | Key Insight |
|---|---|---|---|---|
| **Keyword Fallback** | 0.5532 | 0.5682 | 0.0067 ms | Fast but brittle to phrasing |
| **Legacy TF-IDF MLP** | 0.8511 | 0.8509 | 0.2348 ms | Overconfident (`ECE = 0.2946`) |
| **LightGBM Baseline** | 0.7872 | 0.7869 | 0.2697 ms | Strong tree baseline, single-head |
| **Semantic Probe (LR)** | 0.8947 | 0.8748 | 5.1808 ms | Proves MiniLM + 11 features separate classes well |
| **MultiTaskNICNet (PyTorch)** | **0.8936** | **0.8867** | **0.0369 ms** | Jointly predicts 10 targets; `ECE = 0.0975` |
