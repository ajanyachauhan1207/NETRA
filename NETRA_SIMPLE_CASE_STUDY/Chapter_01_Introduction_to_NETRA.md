# Chapter 1: Introduction to NETRA

## What is NETRA NIC 2.0?

### 1. What is it?
**NETRA** is a multi-agent AI platform. Instead of having just one big chatbot do everything, NETRA has a team of **specialist AI helpers** (called **agents**): one for research, one for coding, one for data/CSV files, one for machine learning, one for images/vision, one for deployment, and one for security.

**NIC 2.0** (Neural Intelligence Core 2.0) is NETRA's **smart traffic controller**. Before calling an expensive AI model (like Google Gemini), NIC 2.0 reads the user's request locally on your computer in a few milliseconds and predicts:
- Which specialist agent should handle this?
- Should we use a **fast** (cheap/quick), **balanced**, or **pro** (deep/expensive) AI model?
- Does this question need a live web search?
- How long might it take, and how many tokens (word pieces) might it cost?

### 2. Why does NETRA need it?
If you send every simple question (like *"What is 2+2?"*) to the biggest, most expensive AI model, you waste time and API money. On the other hand, if you send a hard coding or security audit task to a tiny model, the answer will be poor. NETRA needs NIC 2.0 so it can make smart, fast decisions *before* spending API credits.

### 3. How does it work?
1. A user types a request in the NETRA web interface.
2. FastAPI (the backend web server) receives it.
3. Currently (in **Shadow Mode**), NIC 2.0 runs quietly in the background, makes its prediction, and writes it to a log file (`logs/nic_shadow.jsonl`) so you can check how accurate it is.
4. Meanwhile, NETRA's existing router sends the request to the right specialist agent, which uses tools (like web search or Python) and Gemini to produce the answer.

### 4. Real-world example
Think of a **hospital reception desk (triage nurse)**:
- When a patient walks in, they don't immediately go into an expensive surgery room.
- A triage nurse (**NIC 2.0**) quickly listens to the symptoms in 10 seconds and decides: *"This needs a skin doctor, not heart surgery, and we don't need an X-ray."*
- Right now, because the new triage nurse is still in training (**Shadow Mode**), a senior doctor still makes the final call while writing down whether the new nurse guessed right!

### 5. Where is it in my code?
- Main API server: [api/main.py](file:///d:/netra/api/main.py)
- Main v1 orchestrator (brain that runs tasks): `run_task()` in [core/orchestrator.py](file:///d:/netra/core/orchestrator.py#L185)
- NIC 2.0 serving adapter: `NICServingAdapter.recommend()` in [nic/serving/adapter.py](file:///d:/netra/nic/serving/adapter.py#L118)
- Specialist agents: `agents/` (`research.py`, `code.py`, `data.py`, `ml.py`, `vision.py`, `deploy.py`, `security.py`, `eval_agent.py`)

### 6. What should I remember?
- **NETRA** = the whole AI platform (web UI + backend + specialist agents + tools).
- **NIC 2.0** = the smart local ML decision-maker that predicts *who* should answer and *how* (currently in Shadow Mode).
- **NMO + CIE + RAG** = NETRA 2.0's newer backend engine for running multiple agents in parallel, shrinking context, and searching uploaded documents.
