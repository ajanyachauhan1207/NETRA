# NETRA 2.0 — Execution Flow

## 1. DIRECT Strategy
`User -> API Gateway -> NIC (0 LLM calls) -> NMO (selects primary model + budget) -> ModelGateway -> SSE content_delta -> final_completed`

## 2. PARALLEL Strategy
`User -> NIC -> NMO (builds independent DAG nodes) -> ExecutionEngine (asyncio.gather + Semaphore) -> [Agent A, Agent B, ...] -> Synthesis (if >1 node) -> final_completed`

## 3. SEQUENTIAL Strategy
`User -> NIC -> NMO (builds linear dependency DAG) -> Stage 1 (Agent A -> ArtifactRef + AgentHandoff) -> Stage 2 (CIE build_agent_context -> Agent B) -> final_completed`

## 4. HYBRID Strategy
`User -> NIC -> NMO (multi-stage DAG) -> Stage 1 (Parallel independent agents) -> Stage 2 (Dependent downstream agent with CIE-compressed handoffs) -> Synthesis -> final_completed`

## Cancellation & Deadline Propagation
- Every request receives an `overall_deadline_ms` from `NMO` Budget Controller.
- Before each retry or downstream stage, `remaining_ms = deadline - elapsed_ms`; if `<= 0`, the stage transitions to `TIMED_OUT` and partial completed results are preserved.
