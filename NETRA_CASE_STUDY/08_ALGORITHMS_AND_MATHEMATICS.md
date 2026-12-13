# 08 — Algorithms & Mathematical Foundations

## 1. Multi-Class Focal Loss (`nic/models/multitask_net.py:87-98`)
Standard Cross-Entropy treats easy and hard examples equally. Focal Loss down-weights well-classified examples so rare/ambiguous agent classes drive gradient updates:
$$\mathcal{L}_{\text{focal}}(p_t) = -\alpha_t (1 - p_t)^\gamma \log(p_t), \quad p_t = \text{softmax}(z)_{y_{\text{true}}}$$
NETRA uses $\gamma = 1.5$ and smoothed inverse-frequency class weights $\alpha_c = \text{clip}\!\left(\frac{\sqrt{N / (K \cdot n_c)}}{\text{mean}}, 0.5, 2.5\right)$ (`_smoothed_class_weights` @ L101).

## 2. Masked Smooth L1 Regression (`nic/models/multitask_net.py:78-84`)
Because only `23` of `187` dataset rows have real observed latency/tokens, `masked_smooth_l1` multiplies per-sample Huber loss by a binary validity mask $m_i \in \{0, 1\}$ and normalizes by $\max(1, \sum_i m_i)$, preventing missing labels from corrupting gradients.

## 3. Temperature Scaling & Expected Calibration Error (`nic/confidence/calibration.py:46-85`)
Given logits $z \in \mathbb{R}^K$, Temperature Scaling divides logits by scalar $T > 0$ optimized via L-BFGS on validation Negative Log-Likelihood:
$$\hat{p}_k = \frac{\exp(z_k / T)}{\sum_{j=1}^K \exp(z_j / T)}$$
NETRA enforces a **`T >= 1.0` guard** (`nic/serving/adapter.py:74`) so small validation splits never over-sharpen probabilities.
- **ECE**: $\text{ECE} = \sum_{b=1}^B \frac{|B_b|}{N} \left| \text{acc}(B_b) - \text{conf}(B_b) \right|$ (`0.2946` v1 → `0.0975` NIC 2.0).
- **Brier Score**: $\frac{1}{N}\sum_{i=1}^N \sum_{k=1}^K (\hat{p}_{ik} - y_{ik})^2$ (`0.3462` v1 → `0.1642` NIC 2.0).

## 4. Cosine-Similarity & Entropy OOD Detection (`nic/confidence/calibration.py:110`)
For a normalized query embedding $\hat{e}(q)$ and training embeddings $\{\hat{e}_i\}_{i=1}^M$:
$$s_{\max}(q) = \max_{i=1\dots M} (\hat{e}(q) \cdot \hat{e}_i), \qquad H_{\text{norm}}(p) = -\frac{\sum_{k=1}^K p_k \log p_k}{\log K}$$
A prompt is flagged **`is_ood = True`** if $s_{\max}(q) < \tau_{\text{sim}}$ (`0.25` serving) **or** $H_{\text{norm}}(p) > 0.80$, forcing `confidence_band = "low"` and safe fallback.

## 5. Constrained LinUCB Contextual Bandit (`nic/bandits/contextual_bandit.py:54-120`)
For each allowed `(tier, search)` arm $a$, LinUCB maintains ridge-regression matrix $A_a = D_a^\top D_a + \lambda I_d$ ($d=6, \lambda=1.0$) and reward vector $b_a$:
$$\hat{\theta}_a = A_a^{-1} b_a, \qquad \text{UCB}_a(x) = \hat{\theta}_a^\top x + \alpha \sqrt{x^\top A_a^{-1} x}$$
with reward $R = w_q Q - w_l \text{Lat}_{\text{norm}} - w_c \text{Tok}_{\text{norm}} - w_f \mathbb{I}[\text{failed}]$ (`compute_reward` @ L22).

## 6. Hybrid RAG Reciprocal Rank Fusion (`rag/retriever.py`) & DAG Scheduling (`nmo/nmo_engine.py:55`)
- **RRF** combines dense vector rank $r_{\text{vec}}(d)$ and BM25 rank $r_{\text{bm25}}(d)$: $\text{score}(d) = \sum_{s} \frac{w_s}{k + r_s(d)}$.
- **DAG Stages**: `NMOEngine.resolve_stages()` performs Kahn-style topological layering so independent nodes run concurrently via `asyncio.gather()` under `asyncio.Semaphore`.
