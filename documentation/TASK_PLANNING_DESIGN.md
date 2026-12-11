# Module 1: Hierarchical Task Planning Design

## Hierarchy
1. **MasterObjective**: Top-level user goal, global deadline, overall acceptance criteria, and max budget.
2. **SubObjective**: Logical milestone grouping related atomic tasks with priority (`1..5`) and completion criteria.
3. **AtomicTask**: Executable leaf unit mapped to one specialist agent (`agent_id`), explicit `depends_on`, `acceptance_criteria`, `token_budget`, `timeout_s`, and `priority`.

## Dynamic Decomposition (NMO-Gated)
- An agent or node that encounters a multi-part blocker may submit a `DecompositionRequest(node_id, reason, proposed_subtasks)`.
- `NMOEngine` approves decomposition only if:
  1. Depth limit (`max_depth=3`) and total node cap (`max_nodes=16`) are not exceeded.
  2. Proposed subtasks are non-redundant (preventing unnecessary fragmentation).
  3. Remaining global deadline and token budget permit execution.
