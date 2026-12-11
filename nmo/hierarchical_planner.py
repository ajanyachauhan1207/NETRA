"""Module 1: Hierarchical Task Planner with NMO-gated dynamic decomposition."""

import uuid
from typing import Literal
from pydantic import BaseModel, Field

from cie.profiles import get_agent_profile
from nic.classifier import classify_request
from nmo.nmo_engine import NMOEngine, get_nmo_engine
from nmo.schemas import ExecutionPlan, PlanNode


class AtomicTask(BaseModel):
    task_id: str
    sub_objective_id: str
    agent_id: str
    instruction: str
    depends_on: list[str] = Field(default_factory=list)
    priority: int = 3  # 1 (highest) .. 5
    acceptance_criteria: list[str] = Field(default_factory=list)
    deadline_s: float = 35.0
    depth: int = 1


class SubObjective(BaseModel):
    sub_objective_id: str
    title: str
    priority: int = 3
    completion_criteria: str = ""
    tasks: list[AtomicTask] = Field(default_factory=list)


class MasterObjective(BaseModel):
    objective_id: str
    goal: str
    overall_deadline_s: float = 90.0
    acceptance_criteria: list[str] = Field(default_factory=list)
    sub_objectives: list[SubObjective] = Field(default_factory=list)


class DecompositionRequest(BaseModel):
    parent_task_id: str
    requesting_agent: str
    reason: str
    proposed_tasks: list[dict] = Field(default_factory=list)


class DecompositionDecision(BaseModel):
    approved: bool
    reason: str
    added_tasks: list[AtomicTask] = Field(default_factory=list)


class HierarchicalTaskPlanner:
    """Builds Master -> SubObjective -> AtomicTask trees and gates dynamic decomposition."""

    def __init__(self, nmo: NMOEngine | None = None, max_depth: int = 3, max_nodes: int = 16) -> None:
        self._nmo = nmo or get_nmo_engine()
        self.max_depth = max_depth
        self.max_nodes = max_nodes

    def plan_hierarchy(self, goal: str, *, overall_deadline_s: float = 90.0) -> MasterObjective:
        obj_id = uuid.uuid4().hex[:12]
        cls = classify_request(goal)
        agents = cls.estimated_agents or ["research"]

        sub_objs: list[SubObjective] = []
        if cls.execution_strategy == "DIRECT" and len(agents) == 1:
            ag = agents[0]
            t = AtomicTask(
                task_id="t1",
                sub_objective_id="so1",
                agent_id=ag,
                instruction=goal,
                priority=1,
                acceptance_criteria=["Provide verified, concise response addressing the goal"],
                deadline_s=min(30.0, overall_deadline_s),
            )
            sub_objs.append(SubObjective(sub_objective_id="so1", title="Direct Execution", priority=1, completion_criteria="Task verified", tasks=[t]))
        else:
            prev_tid: str | None = None
            tasks: list[AtomicTask] = []
            for idx, ag in enumerate(agents, 1):
                tid = f"t{idx}"
                deps = [] if cls.execution_strategy == "PARALLEL" else ([prev_tid] if prev_tid else [])
                if cls.execution_strategy == "HYBRID" and idx < len(agents):
                    deps = []
                elif cls.execution_strategy == "HYBRID" and idx == len(agents):
                    deps = [f"t{i}" for i in range(1, len(agents))]
                tasks.append(
                    AtomicTask(
                        task_id=tid,
                        sub_objective_id="so1",
                        agent_id=ag,
                        instruction=goal,
                        depends_on=deps,
                        priority=1 if idx == 1 else 2,
                        acceptance_criteria=[f"{ag} completes assigned step with evidence"],
                        deadline_s=min(40.0, overall_deadline_s),
                    )
                )
                prev_tid = tid
            sub_objs.append(
                SubObjective(
                    sub_objective_id="so1",
                    title=f"{cls.execution_strategy} Workflow",
                    priority=1,
                    completion_criteria="All atomic tasks verified",
                    tasks=tasks,
                )
            )

        return MasterObjective(
            objective_id=obj_id,
            goal=goal,
            overall_deadline_s=overall_deadline_s,
            acceptance_criteria=["All sub-objectives completed and verified"],
            sub_objectives=sub_objs,
        )

    def approve_decomposition(
        self,
        hierarchy: MasterObjective,
        req: DecompositionRequest,
    ) -> DecompositionDecision:
        """NMO gate: prevent excessive fragmentation or depth overflow."""
        all_tasks = [t for so in hierarchy.sub_objectives for t in so.tasks]
        parent = next((t for t in all_tasks if t.task_id == req.parent_task_id), None)
        if parent is None:
            return DecompositionDecision(approved=False, reason="Unknown parent_task_id")
        if parent.depth >= self.max_depth:
            return DecompositionDecision(approved=False, reason=f"Max decomposition depth ({self.max_depth}) reached")
        if len(all_tasks) + len(req.proposed_tasks) > self.max_nodes:
            return DecompositionDecision(approved=False, reason=f"Exceeds max_nodes ({self.max_nodes})")
        if not req.proposed_tasks:
            return DecompositionDecision(approved=False, reason="No subtasks proposed")

        existing_instrs = {t.instruction.strip().lower() for t in all_tasks}
        added: list[AtomicTask] = []
        for idx, raw in enumerate(req.proposed_tasks, 1):
            instr = str(raw.get("instruction") or "").strip()
            ag = str(raw.get("agent_id") or parent.agent_id).strip()
            if not instr or instr.lower() in existing_instrs:
                continue
            existing_instrs.add(instr.lower())
            added.append(
                AtomicTask(
                    task_id=f"{parent.task_id}_d{idx}",
                    sub_objective_id=parent.sub_objective_id,
                    agent_id=ag,
                    instruction=instr,
                    depends_on=list(parent.depends_on),
                    priority=parent.priority,
                    acceptance_criteria=list(raw.get("acceptance_criteria") or [f"{ag} step verified"]),
                    deadline_s=max(10.0, parent.deadline_s * 0.6),
                    depth=parent.depth + 1,
                )
            )
        if not added:
            return DecompositionDecision(approved=False, reason="All proposed subtasks were empty or redundant")
        for so in hierarchy.sub_objectives:
            if so.sub_objective_id == parent.sub_objective_id:
                so.tasks.extend(added)
                break
        return DecompositionDecision(approved=True, reason="Approved by NMO", added_tasks=added)

    def to_execution_plan(self, hierarchy: MasterObjective) -> ExecutionPlan:
        """Compile MasterObjective into an NMO ExecutionPlan."""
        base = self._nmo.build_plan(hierarchy.goal, task_id=hierarchy.objective_id)
        nodes: list[PlanNode] = []
        for so in sorted(hierarchy.sub_objectives, key=lambda s: s.priority):
            for t in sorted(so.tasks, key=lambda x: x.priority):
                prof = get_agent_profile(t.agent_id)
                nodes.append(
                    PlanNode(
                        node_id=t.task_id,
                        agent_id=t.agent_id,
                        instruction=t.instruction,
                        depends_on=t.depends_on,
                        model_id=base.selected_model_id,
                        provider=base.nodes[0].provider if base.nodes else "openrouter",
                        token_budget=prof.token_budget,
                        timeout_s=t.deadline_s,
                    )
                )
        base.nodes = nodes
        base.stages = self._nmo.resolve_stages(nodes)
        base.requires_synthesis = len(nodes) > 1
        base.budgets.overall_deadline_s = hierarchy.overall_deadline_s
        return base
