# Chapter 11: Complete Technology and Skills Roadmap

Follow this step-by-step roadmap from beginner to advanced so you can build and extend every part of NETRA on your own.

| Order | Skill to Learn | Why You Need It | Where NETRA Uses It | Practice Exercise |
|---|---|---|---|---|
| **1** | **Python Fundamentals & Typing** | Understand classes, functions, `pathlib`, `dataclasses`, `json` | `core/config.py`, `core/models.py` | Write a Python script that reads a `.jsonl` log file and counts how many times each agent ran. |
| **2** | **HTTP, REST APIs & FastAPI** | Understand `GET`/`POST`, JSON, status codes (`200`, `401`, `403`, `503`), and SSE streaming | `api/main.py` | Add a simple `GET /ping` route in a test FastAPI app and call it from `curl` or your browser. |
| **3** | **SQL & Databases (`SQLite`)** | Understand tables, `SELECT`/`INSERT`, transactions, and why we save jobs & RAG chunks | `core/db.py`, `core/jobs.py` | Open `memory/netra.db` with a small Python script and print the last 5 jobs. |
| **4** | **Classical ML (`scikit-learn`, `LightGBM`)** | Learn train/val/test splits, TF-IDF, Logistic Regression, Gradient Boosting, Accuracy vs. Macro-F1 | `core/neural_router.py`, `nic/models/lightgbm_baseline.py` | Train a tiny 3-class text classifier on 30 sample prompts without letting duplicates leak into test. |
| **5** | **Embeddings & PyTorch Basics** | Learn tensors, `nn.Linear`, `ReLU`/`GELU`, softmax, Cross-Entropy / Focal Loss | `nic/encoders/semantic_encoder.py`, `nic/models/multitask_net.py` | Build a 2-layer PyTorch MLP on random 395-dim vectors and print output shapes. |
| **6** | **Calibration, OOD & Bandits** | Learn why confidence needs Temperature Scaling, cosine similarity for OOD, and LinUCB exploration | `nic/confidence/calibration.py`, `nic/bandits/contextual_bandit.py` | Compute cosine similarity between two 3-element NumPy arrays and test an OOD threshold. |
| **7** | **React + TypeScript + Canvas/Three.js** | Understand components, state, `fetch()` SSE streams, and `requestAnimationFrame` loops | `apps/frontend/src/` | Trace `streamSearch()` in `netra.ts` and watch how `netraEventBridge` updates the Eye & MITHI. |
| **8** | **Multi-Agent Orchestration (`LangGraph`, `NMO`, `CIE`, `RAG`)** | Combine planners, DAG parallel stages, token budgets, and BM25+Vector retrieval | `core/orchestrator.py`, `nmo/`, `cie/`, `rag/` | Add a new specialist prompt chip or inspect `NMOEngine.resolve_stages()` on a 3-step task. |
