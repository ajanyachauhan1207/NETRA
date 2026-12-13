# Chapter 12: Questions and Answers (Practice & Interviews)

## Basic Questions
**Q1: What is NETRA in one sentence?**  
**A:** NETRA is a multi-agent AI platform where a FastAPI backend, specialist AI agents, and a local ML routing core (**NIC 2.0**) work behind an interactive React + 3D Eye + 2D MITHI interface.

**Q2: What is the difference between NETRA and NIC 2.0?**  
**A:** **NETRA** is the entire platform (UI, server, agents, tools, RAG, database). **NIC 2.0** (`nic/`) is the smart local machine-learning brain inside NETRA that predicts which agent, model tier, and search mode to use.

---

## AI / Machine Learning Questions
**Q3: Why does `SemanticEncoder` add 11 extra features to MiniLM's 384 numbers?**  
**A:** MiniLM captures general English meaning (`384` numbers), while the `11` extra clues explicitly highlight strong routing signals like `.py` vs `.csv` vs `.png` extensions, question marks, and prompt length (`395` total).

**Q4: Why not just use one model instead of 8?**  
**A:** Each piece solves a different problem: `MiniLM` understands text meaning, `MultiTaskNICNet` predicts 10 discrete routing decisions in `0.037 ms`, `GBR` predicts numeric latency/tokens, `TemperatureScaler + OODDetector` catch gibberish and calibrate honesty (`ECE = 0.0975`), and `ConstrainedLinUCB` adapts tier/search choices online.

**Q5: How do you stop NIC 2.0 from trusting a confident-looking guess on gibberish?**  
**A:** `OODDetector` (`nic/confidence/calibration.py`) checks cosine similarity against known training prompts (`< 0.25`) and prediction entropy (`> 0.80`). If triggered, `is_ood = True` forces `confidence_band = "low"` and falls back safely.

**Q6: How did you prevent data leakage when training NIC 2.0?**  
**A:** `nic/feedback/dataset_builder.py` deduplicates prompts (`211` → `187`) *before* splitting into `112 train / 28 val / 47 test`, and calibration/OOD thresholds are fit only on `val`, never on `test`.

---

## Architecture & Engineering Questions
**Q7: How does the React frontend get live streaming answers from Python?**  
**A:** Through **HTTP Server-Sent Events (SSE)** via `POST /search/stream` and `GET /jobs/{job_id}/stream` (`apps/frontend/src/lib/netra.ts`).

**Q8: Is NIC 2.0 making live routing decisions right now?**  
**A:** **No.** It is in **Shadow Mode** (`deployment_mode = "shadow"`). It logs predictions to `logs/nic_shadow.jsonl`, and needs **≥ 50** genuine live routing outcomes before we can safely evaluate promoting it to **Assisted Mode**.

**Q9: How does NETRA protect user secrets and risky Python execution?**  
**A:** `.env` holds `GEMINI_API_KEY` on the server only; `core/rbac.py` enforces `viewer < runner < admin`; `core/policies.py` gates `write_file` and `run_python` behind approvals; and `core/tools.py` strips secrets or runs code in an isolated `--network=none` Docker container.
