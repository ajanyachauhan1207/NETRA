# NETRA 2.0 — Advanced Autonomous Execution Architecture

## Overview
Evolves NETRA 2.0 incrementally from a multi-agent response orchestrator into a **durable, self-verifying autonomous execution platform** without rebuilding existing working subsystems (`nmo/`, `cie/`, `core/execution_engine.py`, `core/model_gateway.py`, `core/artifacts.py`, `core/reliability.py`).

## Reusable Foundations
- **NMO (`nmo/nmo_engine.py`)**: Extended with Hierarchical Task Planning (Master -> Sub-Objectives -> Atomic Tasks) and NMO-gated dynamic decomposition.
- **DAG Execution (`core/execution_engine.py`)**: Extended with critical-path detection, dynamic node insertion, and failed-node recovery without restarting completed branches.
- **CIE (`cie/`) & Artifacts (`core/artifacts.py`)**: Extended with Project Intelligence (session/project/execution memory, project state snapshots, Architectural Decision Records, and execution checkpoints).
- **Evaluation (`agents/eval_agent.py`)**: Upgraded with deterministic domain-specific verifiers (software, research, analytical).
- **Tools (`core/tools.py`, `core/policies.py`)**: Wrapped in a centralized schema-validated `ToolRegistry` with deadlines, resource limits, and audit logs.
- **Jobs (`core/jobs.py`)**: Extended into durable background execution with pause/resume, checkpointing, and crash recovery.
- **Model Gateway (`core/model_gateway.py`)**: Extended with an Adaptive Resource Manager optimized for a single `OPENROUTER_API_KEY` (adaptive concurrency, backpressure, rate-limit detection).
