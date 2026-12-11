"""NMO — Neural Model Orchestrator: Model Router, DAG Planner, Dependency Resolver & Budget Controller."""

import uuid
from cie.profiles import get_agent_profile
from core.model_gateway import ModelGateway, get_model_gateway
from core.model_registry import ModelRegistry, get_model_registry
from nic.classifier import NICClassification, classify_request
from nmo.schemas import BudgetAllocation, ExecutionPlan, PlanNode


class NMOEngine:
    """Central intelligence and decision-making orchestrator for NETRA 2.0."""

    def __init__(
        self,
        registry: ModelRegistry | None = None,
        gateway: ModelGateway | None = None,
    ) -> None:
        self._registry = registry or get_model_registry()
        self._gateway = gateway or get_model_gateway()

    def select_models(self, cls: NICClassification) -> tuple[str, str, str]:
        """Model Router: return (primary_model_id, fallback_model_id, provider)."""
        avail = self._gateway.available_providers()
        provider = "openrouter" if "openrouter" in avail else ("gemini" if "gemini" in avail else "openrouter")
        role = "specialist" if cls.complexity == "high" and cls.category in ("code", "security", "ml") else "primary"
        primary = self._registry.select(
            role=role,  # type: ignore[arg-type]
            provider=provider,  # type: ignore[arg-type]
            requires_tools=cls.tools_required,
            requires_vision=cls.multimodal_required,
        )
        fallback = self._registry.select(role="fallback", provider=provider)  # type: ignore[arg-type]
        return (
            primary.model_id if primary else "google/gemini-2.5-flash",
            fallback.model_id if fallback else "openai/gpt-4o-mini",
            provider,
        )

    def allocate_budgets(self, cls: NICClassification, num_nodes: int) -> BudgetAllocation:
        """Budget Controller: allocate token, deadline, concurrency, and retry budgets."""
        if cls.complexity == "low":
            return BudgetAllocation(total_token_budget=6_000, overall_deadline_s=20.0, max_concurrent_agents=2, max_model_calls=4, max_retries=1)
        if cls.complexity == "medium":
            return BudgetAllocation(total_token_budget=14_000, overall_deadline_s=45.0, max_concurrent_agents=3, max_model_calls=8, max_retries=2)
        return BudgetAllocation(
            total_token_budget=max(16_000, num_nodes * 4_000),
            overall_deadline_s=90.0,
            max_concurrent_agents=4,
            max_model_calls=14,
            max_retries=2,
        )

    @staticmethod
    def resolve_stages(nodes: list[PlanNode]) -> list[list[str]]:
        """Dependency Resolver: topological sort into parallelizable stages."""
        remaining = {n.node_id: set(n.depends_on) for n in nodes}
        stages: list[list[str]] = []
        done: set[str] = set()
        while remaining:
            ready = [nid for nid, deps in remaining.items() if deps.issubset(done)]
            if not ready:
                ready = [next(iter(remaining))]
            stages.append(ready)
            for nid in ready:
                done.add(nid)
                remaining.pop(nid, None)
        return stages

    def build_plan(self, task: str, *, has_attachments: bool = False, task_id: str | None = None) -> ExecutionPlan:
        """Build a validated ExecutionPlan with DAG nodes, stages, models, and budgets."""
        tid = task_id or uuid.uuid4().hex[:12]
        cls = classify_request(task, has_attachments=has_attachments)
        primary_id, fallback_id, provider = self.select_models(cls)

        nodes: list[PlanNode] = []
        agents = cls.estimated_agents or ["research"]
        if cls.execution_strategy == "DIRECT":
            ag = agents[0]
            prof = get_agent_profile(ag)
            nodes.append(
                PlanNode(
                    node_id="n1",
                    agent_id=ag,
                    instruction=task,
                    depends_on=[],
                    model_id=primary_id,
                    provider=provider,
                    token_budget=prof.token_budget,
                    timeout_s=min(30.0, cls.latency_budget_ms / 1000.0),
                )
            )
        elif cls.execution_strategy == "PARALLEL":
            for idx, ag in enumerate(agents, 1):
                prof = get_agent_profile(ag)
                nodes.append(
                    PlanNode(
                        node_id=f"n{idx}",
                        agent_id=ag,
                        instruction=task,
                        depends_on=[],
                        model_id=primary_id,
                        provider=provider,
                        token_budget=prof.token_budget,
                        timeout_s=30.0,
                    )
                )
        elif cls.execution_strategy == "HYBRID" and len(agents) >= 3:
            # Run first N-1 independent agents in parallel, final agent depends on them
            dep_ids = []
            for idx, ag in enumerate(agents[:-1], 1):
                nid = f"n{idx}"
                dep_ids.append(nid)
                prof = get_agent_profile(ag)
                nodes.append(
                    PlanNode(
                        node_id=nid,
                        agent_id=ag,
                        instruction=task,
                        depends_on=[],
                        model_id=primary_id,
                        provider=provider,
                        token_budget=prof.token_budget,
                        timeout_s=35.0,
                    )
                )
            last_ag = agents[-1]
            nodes.append(
                PlanNode(
                    node_id=f"n{len(agents)}",
                    agent_id=last_ag,
                    instruction=task,
                    depends_on=dep_ids,
                    model_id=primary_id,
                    provider=provider,
                    token_budget=get_agent_profile(last_ag).token_budget,
                    timeout_s=35.0,
                )
            )
        else:
            prev_id: str | None = None
            for idx, ag in enumerate(agents, 1):
                nid = f"n{idx}"
                nodes.append(
                    PlanNode(
                        node_id=nid,
                        agent_id=ag,
                        instruction=task,
                        depends_on=[prev_id] if prev_id else [],
                        model_id=primary_id,
                        provider=provider,
                        token_budget=get_agent_profile(ag).token_budget,
                        timeout_s=35.0,
                    )
                )
                prev_id = nid

        stages = self.resolve_stages(nodes)
        budgets = self.allocate_budgets(cls, len(nodes))
        return ExecutionPlan(
            task_id=tid,
            task=task,
            classification=cls,
            strategy=cls.execution_strategy,
            nodes=nodes,
            stages=stages,
            budgets=budgets,
            requires_synthesis=len(nodes) > 1,
            selected_model_id=primary_id,
            fallback_model_id=fallback_id,
        )

    def health(self) -> dict:
        return self._gateway.health_status()


_DEFAULT_NMO = NMOEngine()


def get_nmo_engine() -> NMOEngine:
    """Return the process-wide NMOEngine singleton."""
    return _DEFAULT_NMO
