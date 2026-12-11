"""LangGraph orchestrator. Routes each task to one agent."""

import time

from langgraph.graph import END, START, StateGraph

from agents.code import run as run_code
from agents.data import run as run_data
from agents.deploy import run as run_deploy
from agents.ml import run as run_ml
from agents.research import run as run_research
from agents.security import run as run_security
from agents.vision import run as run_vision
from core.llm import ask
from core.models import AgentName, TaskResponse, TaskState
from core.neural_router import classify_with_confidence, predict_execution_strategy, predict_tier
from core.plugins import get_plugin_module, match_plugin_keyword
from core.router_outcomes import record_outcome
from core.telemetry import record_latency, record_router_decision

_VALID: tuple[str, ...] = (
    "research",
    "code",
    "data",
    "ml",
    "vision",
    "deploy",
    "security",
)

_ROUTER_PROMPT = (
    "Route the task to exactly one agent.\n"
    "research: find, explain, compare or summarize information.\n"
    "code: write, run, debug or refactor software.\n"
    "data: inspect, clean, profile or analyze a dataset or CSV.\n"
    "ml: train, compare, tune or explain ML models on a dataset.\n"
    "vision: extract text (OCR) or analyze images, screenshots, charts or PDFs.\n"
    "deploy: prepare Dockerfiles, env templates, health checks, logs or rollbacks.\n"
    "security: scan the project for leaked secrets, risky code or unsafe tool access.\n"
    "Reply with one word only: research, code, data, ml, vision, deploy, or security.\n\n"
    "Task: {task}"
)

# Fallback when the LLM router fails.
_SECURITY_HINTS: tuple[str, ...] = (
    "security",
    "vulnerab",
    "secret",
    "audit",
)
_VISION_HINTS: tuple[str, ...] = (
    "screenshot",
    "image",
    "diagram",
    "chart",
    "ocr",
    ".png",
    ".jpg",
    ".pdf",
)
_DEPLOY_HINTS: tuple[str, ...] = (
    "docker",
    "deploy",
    "ci/cd",
    "rollback",
    "health",
    "env template",
)
_ML_HINTS: tuple[str, ...] = (
    "train",
    "predict",
    "classif",
    "regress",
    "model",
)
_DATA_HINTS: tuple[str, ...] = (
    "csv",
    "dataset",
    "clean",
    "outlier",
    "schema",
    "missing",
    "eda",
    "correlat",
)
_CODE_HINTS: tuple[str, ...] = (
    "code",
    "implement",
    "function",
    "bug",
    "refactor",
    "script",
)


def _keyword_route(text: str) -> str:
    if any(h in text for h in _SECURITY_HINTS):
        return "security"
    if any(h in text for h in _VISION_HINTS):
        return "vision"
    if any(h in text for h in _DEPLOY_HINTS):
        return "deploy"
    if any(h in text for h in _ML_HINTS):
        return "ml"
    if any(h in text for h in _DATA_HINTS):
        return "data"
    if any(h in text for h in _CODE_HINTS):
        return "code"
    return "research"


def choose_agent(state: TaskState) -> AgentName:
    """Tiered routing: honored NIC override if set; else high-conf neural; medium tie-break; low LLM."""
    if state.agent in _VALID:
        return state.agent  # type: ignore[return-value]
    tier_pred = state.tier or "balanced"
    try:
        cls = classify_with_confidence(state.task)
        neural_agent = cls.get("agent")
        conf = float(cls.get("confidence") or 0.0)
        band = cls.get("band", "low")
        tier_pred = cls.get("tier") or tier_pred
        if neural_agent in _VALID:
            if band == "high":
                record_router_decision(neural_agent, tier_pred, band, "high_direct")
                print(f"[router] neural high ({conf:.2f}) -> {neural_agent}")
                return neural_agent  # type: ignore[return-value]
            if band == "medium":
                kw = _keyword_route(state.task.lower())
                chosen = kw if kw != "research" and kw != neural_agent and kw in _VALID else neural_agent
                record_router_decision(chosen, tier_pred, band, "medium_tiebreak")
                print(f"[router] neural medium ({conf:.2f}, kw={kw}) -> {chosen}")
                return chosen  # type: ignore[return-value]
    except Exception:
        pass
    answer = ask(_ROUTER_PROMPT.format(task=state.task), tier="fast")
    answer = answer.strip().lower().strip(".'\"` \n")
    if answer in _VALID:
        record_router_decision(answer, tier_pred, "low", "low_llm")
        print(f"[router] llm -> {answer}")
        return answer  # type: ignore[return-value]
    fallback = _keyword_route(state.task.lower())
    record_router_decision(fallback, tier_pred, "low", "keyword")
    print(f"[router] keyword fallback -> {fallback}")
    return fallback  # type: ignore[return-value]


def build_graph():
    """Compile the route -> agent graph."""
    graph = StateGraph(TaskState)
    graph.add_node("research", run_research)
    graph.add_node("code", run_code)
    graph.add_node("data", run_data)
    graph.add_node("ml", run_ml)
    graph.add_node("vision", run_vision)
    graph.add_node("deploy", run_deploy)
    graph.add_node("security", run_security)
    graph.add_conditional_edges(
        START,
        choose_agent,
        {
            "research": "research",
            "code": "code",
            "data": "data",
            "ml": "ml",
            "vision": "vision",
            "deploy": "deploy",
            "security": "security",
        },
    )
    graph.add_edge("research", END)
    graph.add_edge("code", END)
    graph.add_edge("data", END)
    graph.add_edge("ml", END)
    graph.add_edge("vision", END)
    graph.add_edge("deploy", END)
    graph.add_edge("security", END)
    return graph.compile()


# One compiled graph for the process.
orchestrator = build_graph()


def run_task(task: str, require_approval: bool = False, tier: str | None = None) -> TaskResponse:
    """Run a task through the orchestrator (or a matched plugin) and return the API model."""
    t_start = time.perf_counter()
    strat = {}
    try:
        strat = predict_execution_strategy(task)
    except Exception:
        pass
    chosen_tier = tier or strat.get("tier") or "balanced"
    nic_agent_override: str | None = None
    nic_rec = None
    try:
        from nic.config import get_nic_config
        from nic.serving import recommend as nic_recommend

        cfg = get_nic_config()
        nic_rec = nic_recommend(task, explicit_tier=tier)
        is_ood = bool(nic_rec.uncertainty.get("is_ood", False))
        if nic_rec.deployment_mode == "assisted" and nic_rec.confidence_band != "low" and not is_ood:
            chosen_tier = tier or nic_rec.model_tier
            if nic_rec.confidence_band == "high" and nic_rec.agents and nic_rec.agents[0] in _VALID:
                nic_agent_override = nic_rec.agents[0]
        elif nic_rec.deployment_mode == "active" and nic_rec.confidence_band != "low" and not is_ood:
            if "model_tier" in cfg.active_allowed_decisions:
                chosen_tier = tier or nic_rec.model_tier
            if "agent" in cfg.active_allowed_decisions and nic_rec.confidence_band == "high" and nic_rec.agents and nic_rec.agents[0] in _VALID:
                nic_agent_override = nic_rec.agents[0]
    except Exception:
        pass
    nic_meta = (
        {
            "request_id": nic_rec.request_id,
            "predicted_agent": nic_rec.agents[0] if nic_rec.agents else None,
            "predicted_model_tier": nic_rec.model_tier,
            "predicted_search_strategy": nic_rec.search_strategy,
            "confidence_band": nic_rec.confidence_band,
            "is_ood": bool(nic_rec.uncertainty.get("is_ood", False)),
            "predicted_latency_ms": nic_rec.predicted_latency_ms,
            "predicted_tokens": nic_rec.predicted_tokens,
            "fallback_status": nic_rec.fallback_recommendation,
        }
        if nic_rec is not None
        else {}
    )
    plugin_hit = match_plugin_keyword(task)
    if plugin_hit:
        pmod = get_plugin_module(plugin_hit)
        if pmod is not None:
            out = pmod.run(
                TaskState(
                    task=task,
                    agent=plugin_hit,
                    require_approval=require_approval,
                    tier=chosen_tier,
                )
            )
            elapsed_ms = (time.perf_counter() - t_start) * 1000.0
            record_latency("agent_ms", elapsed_ms)
            record_outcome(
                task=task,
                category=strat.get("intent", "plugin"),
                selected_model=chosen_tier,
                selected_agent=plugin_hit,
                strategy="plugin",
                confidence=float(strat.get("confidence") or 1.0),
                total_latency_ms=elapsed_ms,
                agent_ms=elapsed_ms,
                tokens=None,
                status=out.get("status", "completed"),
                **nic_meta,
            )
            return TaskResponse(
                task=task,
                agent=plugin_hit,
                result=out.get("result", ""),
                status=out.get("status", "completed"),
                approval_id=out.get("approval_id"),
            )
    task_for_agent = task
    try:
        from rag import agentic_retrieve

        rag_res = agentic_retrieve(task, agent_id=nic_agent_override or str(strat.get("agent") or "research"))
        if rag_res.compressed_context:
            task_for_agent = f"{task}\n\n{rag_res.compressed_context}"
    except Exception:
        pass
    final = orchestrator.invoke(
        TaskState(
            task=task_for_agent,
            agent=nic_agent_override,  # type: ignore[arg-type]
            require_approval=require_approval,
            tier=chosen_tier,
        )
    )
    elapsed_ms = (time.perf_counter() - t_start) * 1000.0
    record_latency("agent_ms", elapsed_ms)
    state = final if isinstance(final, TaskState) else TaskState.model_validate(final)
    if state.agent is None:
        raise RuntimeError("Orchestrator finished without choosing an agent.")
    try:
        from cie import build_agent_context

        build_agent_context(agent_id=state.agent, task=task)
    except Exception:
        pass
    record_outcome(
        task=task,
        category=strat.get("intent", "unknown"),
        selected_model=chosen_tier,
        selected_agent=state.agent,
        strategy=f"band:{strat.get('band', 'unknown')}",
        confidence=float(strat.get("confidence") or 0.0),
        total_latency_ms=elapsed_ms,
        agent_ms=elapsed_ms,
        tokens=None,
        status=state.status,
        **nic_meta,
    )
    return TaskResponse(
        task=task,
        agent=state.agent,
        result=state.result,
        status=state.status,
        approval_id=state.approval_id,
    )
