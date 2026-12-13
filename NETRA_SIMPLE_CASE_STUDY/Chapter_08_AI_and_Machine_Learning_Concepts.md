# Chapter 8: Understanding the AI & Machine Learning Concepts

Every concept below is explained simply and tied straight back to where it lives in NETRA.

---

### 1. Artificial Intelligence (AI) vs. Machine Learning (ML) vs. Deep Learning (DL)
- **AI:** Any computer program that acts smart (even simple `if/else` rules like `_keyword_route()` in `core/orchestrator.py`).
- **ML:** Programs that learn patterns from example data instead of hand-written `if/else` rules (like `LightGBM` and `GBR` in `nic/`).
- **Deep Learning:** A branch of ML using multi-layered **Neural Networks** (like `MultiTaskNICNet` in PyTorch and `MiniLM` for embeddings).

### 2. NLP (Natural Language Processing) & Embeddings
- **What is it?** Teaching computers to understand human text.
- **Embeddings:** Converting a sentence into a list of numbers (`384` numbers in `SemanticEncoder`) so sentences with similar meanings have similar numbers.
- **In NETRA:** `"debug my python loop"` and `"fix errors in script.py"` get almost identical embeddings, so NIC 2.0 routes both to `code`.

### 3. Classification vs. Regression
- **Classification:** Picking a category from a fixed list (e.g., *Which of the 7 agents?* or *Is tier `fast`, `balanced`, or `pro`?*). `MultiTaskNICNet`'s `agent_head` is classification.
- **Regression:** Predicting a continuous number (e.g., *How many milliseconds will this take?* or *How many tokens?*). `PredictivePerformanceNetwork` (`GBR`) is regression.

### 4. Gradient Boosting (`LightGBM` & `GBR`)
- **What is it?** Training a team of small decision trees one after another, where each new tree focuses on fixing the mistakes of the previous trees.
- **In NETRA:** Used in `nic/models/lightgbm_baseline.py` (benchmark) and `nic/performance/predictor.py` (predicting latency and tokens).

### 5. Loss Functions (`FocalLoss` & `masked_smooth_l1`)
- **What is it?** A score that tells the neural network *"how wrong"* its guess was during training so it can adjust its weights.
- **Focal Loss (`nic/models/multitask_net.py:87`):** Pays extra attention to hard, confusing prompts instead of wasting effort on easy ones.
- **Masked Smooth L1 (line 78):** Ignores missing latency/token labels (`mask = 0`) so missing data doesn't ruin training.

### 6. Model Evaluation (`Accuracy`, `Macro-F1`, `ECE`)
- **Accuracy:** % of guesses that were right (`89.36%` for `MultiTaskNICNet` on test data).
- **Macro-F1:** Average F1 score across *every* agent equally, so rare agents aren't ignored (`0.8867`).
- **ECE (Expected Calibration Error):** Checks if *"80% confident"* really means *"right 80% of the time"*. NIC 2.0 improved ECE from `0.2946` (v1) down to `0.0975`.

### 7. Out-of-Distribution (OOD) Detection (`nic/confidence/calibration.py`)
- **What is it?** Spotting when an input looks completely different from anything the model saw during training (like gibberish `"zxqjvplk 99812"`).
- **In NETRA:** Checks cosine similarity (`< 0.25`) and entropy (`> 0.80`). If flagged OOD, NETRA refuses to trust the neural prediction and falls back safely.

### 8. Contextual Bandits (`ConstrainedLinUCB` in `nic/bandits/contextual_bandit.py`)
- **What is it?** A smart trial-and-error algorithm that tries different `(tier, search)` choices based on context and learns from reward feedback (`quality - latency - cost - failure`), while obeying hard safety rules (`allowed_arms`).
