# Module 2: DAG Execution Engine Design

## Extensions to `core/execution_engine.py`
- **Critical Path Detection**: Compute longest dependency-weighted path (`critical_path_ids`, `critical_path_ms`) across the DAG to prioritize scheduling.
- **Dynamic Task Insertion**: Allow NMO-approved `DecompositionRequest`s to splice new `PlanNode`s into the live DAG without aborting independent branches.
- **Targeted Node Recovery**: On node failure, retry/recover only the failed node (or its fallback) while preserving all `COMPLETED` sibling outputs and checkpoints.
- **Provider-Aware Bounded Concurrency**: Acquire both `asyncio.Semaphore(max_concurrent_agents)` and `AdaptiveResourceManager` slot before invoking external model calls.
