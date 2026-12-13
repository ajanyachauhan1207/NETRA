# Chapter 4: Understanding All 8 Models

Not all 8 components in NETRA are the same kind of AI! Some are **pretrained** (downloaded ready-made), some are **locally trained** on your NETRA dataset, and some are **mathematical decision/safety algorithms**.

| # | Name | Type | Saved Artifact |
|---|---|---|---|
| 1 | **Legacy Neural Router v1** | Locally Trained Classical ML (TF-IDF + MLP) | `memory/router_brain.joblib` |
| 2 | **Semantic Understanding Encoder** | Pretrained Transformer (`all-MiniLM-L6-v2`) + Feature Fusion | HuggingFace cache |
| 3 | **Semantic Understanding Probe** | Locally Trained Linear Classifier (Logistic Regression) | `model_artifacts/semantic_understanding.joblib` |
| 4 | **LightGBM Routing Baseline** | Locally Trained Gradient Boosted Trees | `model_artifacts/lightgbm_baseline.joblib` |
| 5 | **MultiTaskNICNet** | Locally Trained PyTorch Deep Neural Network | `model_artifacts/nic_multitask.pt` |
| 6 | **Predictive Performance Network** | Locally Trained Regression Trees (`GBR`) + Live Telemetry | `model_artifacts/perf_predictor.joblib` |
| 7 | **Calibration & OOD Detector** | Locally Fit Statistical Calibrator + Similarity Detector | `model_artifacts/nic_calibration.joblib` |
| 8 | **Constrained LinUCB Bandit** | Online Reinforcement Learning Algorithm (Contextual Bandit) | `model_artifacts/nic_linucb.joblib` |

*(Plus Google Gemini (`gemini-3.5-flash` / `lite` / `pro`) in `core/llm.py`, which is a **pretrained cloud LLM** called after routing.)*

---

## Model 1: Legacy Neural Router v1 (`core/neural_router.py`)
1. **What is it?** NETRA's original local router that counts words/word-pieces (**TF-IDF**) and uses a small scikit-learn neural classifier to pick an agent (`code`, `research`, `data`, etc.).
2. **Why does NETRA need it?** It was the first step to avoid calling Gemini just to decide which agent should run.
3. **How does it work?** It converts text into word-frequency numbers, passes them to an MLP classifier, and outputs an agent name + confidence score.
4. **Real-world example:** Like sorting mail by scanning for keywords (*"invoice" → Billing*, *"bug" → Tech Support*).
5. **Where is it in my code?** `train_router()` and `predict_agent()` in [core/neural_router.py](file:///d:/netra/core/neural_router.py#L279).
6. **What should I remember?** It got **85.11% test accuracy**, but its confidence scores were badly overconfident (**ECE = 0.2946**) and it struggled when users phrased things with new words. That is why NIC 2.0 was built.

---

## Model 2: Semantic Understanding Encoder (`nic/encoders/semantic_encoder.py`)
1. **What is it?** A translator that turns any English sentence into a list of **395 numbers** representing its *meaning* plus helpful structural clues.
2. **Why does NETRA need it?** Computers can't do math on raw words, and word-counting misses synonyms (*"fix my Python script"* vs *"debug this .py file"*).
3. **How does it work?**
   - First, a **pretrained** MiniLM model (`all-MiniLM-L6-v2`) converts the prompt into **384 numbers** (called **embeddings**). Think of 384 numbers like 384 sliders describing the topic, tone, and meaning of the sentence.
   - Next, NETRA adds **11 hand-crafted clue numbers** (length, `?` mark, file extensions like `.py`/`.csv`/`.png`, and domain keywords).
   - `384 + 11 = 395` numbers! An LRU cache remembers recent sentences so repeat queries drop from **23.5 ms** to **1.621 ms**.
4. **Real-world example:** Plotting books on a library map where books about similar topics sit close together, even if their titles use different words.
5. **Where is it in my code?** `SemanticEncoder.encode_fused()` in [nic/encoders/semantic_encoder.py](file:///d:/netra/nic/encoders/semantic_encoder.py#L42).
6. **What should I remember?** It is **pretrained** (not trained from scratch by you), and it feeds the 395-number vector into Models 3, 4, 5, and 7.

---

## Model 3: Semantic Understanding Probe (`nic/encoders/understanding.py`)
1. **What is it?** A simple **Logistic Regression** test model trained on top of the 395-number embeddings.
2. **Why does NETRA need it?** Before building a deep neural network, good ML engineers check whether a simple linear model can already separate the classes.
3. **How does it work?** It draws straight-line boundaries in the 395-number space to predict agent, complexity, and search need.
4. **Real-world example:** Testing whether a new pair of glasses helps you read an eye chart clearly before buying an expensive microscope.
5. **Where is it in my code?** `SemanticUnderstandingProbe` in [nic/encoders/understanding.py](file:///d:/netra/nic/encoders/understanding.py#L21).
6. **What should I remember?** It hit **89.47% test agent accuracy** and **94.74% search accuracy**, proving MiniLM embeddings worked much better than TF-IDF.

---

## Model 4: LightGBM Routing Baseline (`nic/models/lightgbm_baseline.py`)
1. **What is it?** A **Gradient Boosted Decision Tree** model (**LightGBM**) trained locally to predict `agent` and `tier`.
2. **Why does NETRA need it?** Decision trees are fast and strong on structured data; it serves as a fair scientific benchmark to compare against the PyTorch neural network.
3. **How does it work?** It builds dozens of small yes/no decision trees in sequence, where each new tree fixes mistakes made by earlier trees.
4. **Real-world example:** A game of 20 Questions where each question narrows down the right specialist.
5. **Where is it in my code?** `train_and_evaluate_lightgbm()` in [nic/models/lightgbm_baseline.py](file:///d:/netra/nic/models/lightgbm_baseline.py#L38).
6. **What should I remember?** It achieved **78.72% test accuracy** in **0.15 ms/sample**, but needs separate models for each target instead of sharing knowledge.

---

## Model 5: MultiTaskNICNet (`nic/models/multitask_net.py`)
1. **What is it?** NIC 2.0's main **PyTorch Deep Neural Network** — one shared brain with **10 output heads** predicting everything at once in **0.0369 ms**.
2. **Why does NETRA need it?** Predicting `agent`, `tier`, `search`, `complexity`, and `exec_mode` together lets the shared layers learn richer patterns from small data (`112` training rows).
3. **How does it work?**
   - The 395-number input enters a 2-layer shared trunk (`395 -> 128 -> 96` neurons with `LayerNorm`, `GELU`, and `Dropout(0.15)`).
   - That 96-number summary splits into 10 specialized output heads (`intent`, `agent`, `multi_agent`, `tier`, `search`, `memory`, `exec_mode`, `complexity`, `latency`, `tokens`, `quality`).
4. **Real-world example:** One experienced project manager who reads one email and immediately fills out the whole routing slip (who does it, how urgent, do we need Google, how long it'll take).
5. **Where is it in my code?** `MultiTaskNICNet` in [nic/models/multitask_net.py](file:///d:/netra/nic/models/multitask_net.py#L35).
6. **What should I remember?** It achieved **89.36% test agent accuracy**, **0.8867 Macro-F1**, and **91.49% search accuracy**.

---

## Model 6: Predictive Performance Network (`nic/performance/predictor.py`)
1. **What is it?** A **regression model** (**GradientBoostingRegressor**) that predicts *numbers*: how many milliseconds the task will take and how many tokens it will use.
2. **Why does NETRA need it?** Users and orchestrators need realistic time/cost budgets *before* running an agent.
3. **How does it work?** It takes 11 execution clues (`tier`, `complexity`, `search`, `memory`, `multi_agent`, `char_len`), predicts latency & tokens using GBR (chosen over Ridge & LightGBM via cross-validation), and blends with live telemetry averages from `core/telemetry.py`.
4. **Real-world example:** Google Maps estimating *"24 minutes with current traffic"* before you start driving.
5. **Where is it in my code?** `PredictivePerformanceNetwork` in [nic/performance/predictor.py](file:///d:/netra/nic/performance/predictor.py#L103).
6. **What should I remember?** Only **23** real observed logs existed during initial training, so its predictions will get much sharper as more live runs accumulate.

---

## Model 7: Confidence Calibration & OOD Detector (`nic/confidence/calibration.py`)
1. **What is it?** Two safety checks: **Temperature Scaling** (makes confidence percentages honest) and **OOD Detection** (catches weird/gibberish inputs).
2. **Why does NETRA need it?** Neural networks often say *"I am 94% sure!"* even when given total nonsense like `"zxqjvplk blorbify 99812"`.
3. **How does it work?**
   - **TemperatureScaler** divides logits by a learned number $T$ (guarded so $T \ge 1.0$) to keep probabilities honest (**Test ECE dropped from 0.2946 → 0.0975**).
   - **OODDetector** compares the prompt's embedding to all known training embeddings using **cosine similarity**. If it's too far away (`< 0.25`) or entropy is too high (`> 0.80`), it marks `is_ood = True` and forces a safe fallback.
4. **Real-world example:** A bouncer checking whether someone's ID actually looks like a real pass before letting them into the building.
5. **Where is it in my code?** `TemperatureScaler` & `OODDetector` in [nic/confidence/calibration.py](file:///d:/netra/nic/confidence/calibration.py#L56).
6. **What should I remember?** In Shadow Validation, `OODDetector` caught gibberish prompts even when raw model confidence was `93.5%`.

---

## Model 8: Constrained LinUCB Contextual Bandit (`nic/bandits/contextual_bandit.py`)
1. **What is it?** An **online learning algorithm** that tests and learns which `(model_tier, search_mode)` combo gives the best quality-vs-speed reward over time.
2. **Why does NETRA need it?** Static rules can't adapt if one model tier gets slower or cheaper over time.
3. **How does it work?**
   - First, `allowed_arms()` blocks unsafe choices (e.g., never use `fast` tier for `high` complexity).
   - Then **LinUCB** scores the remaining 6 arms using expected reward + an exploration bonus for less-tested arms.
4. **Real-world example:** Choosing which route to drive to work: you mostly take your favorite fast road, but occasionally try a side street to see if traffic improved — while *never* driving down a closed road (`allowed_arms`).
5. **Where is it in my code?** `ConstrainedLinUCB` in [nic/bandits/contextual_bandit.py](file:///d:/netra/nic/bandits/contextual_bandit.py#L54).
6. **What should I remember?** In 350 simulated episodes it beat the static baseline (`0.7965` vs `0.7840`), and in Shadow Mode it only records suggestions without overriding live routing.
