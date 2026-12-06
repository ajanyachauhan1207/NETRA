"""LangGraph orchestrator. Routes each task to one agent."""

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
from core.neural_router import predict_agent, predict_tier
from core.plugins import get_plugin_module, match_plugin_keyword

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
    """Route via local MLP neural router when confident, else LLM, else keywords."""
    try:
        neural_agent, conf = predict_agent(state.task)
        if neural_agent in _VALID:
            print(f"[router] neural ({conf:.2f}) -> {neural_agent}")
            return neural_agent  # type: ignore[return-value]
    except Exception:
        pass
    answer = ask(_ROUTER_PROMPT.format(task=state.task), tier="fast")
    answer = answer.strip().lower().strip(".'\"` \n")
    if answer in _VALID:
        print(f"[router] llm -> {answer}")
        return answer  # type: ignore[return-value]
    fallback = _keyword_route(state.task.lower())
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
    chosen_tier = tier
    if chosen_tier is None:
        try:
            chosen_tier = predict_tier(task)["tier"]
        except Exception:
            chosen_tier = "balanced"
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
            return TaskResponse(
                task=task,
                agent=plugin_hit,
                result=out.get("result", ""),
                status=out.get("status", "completed"),
                approval_id=out.get("approval_id"),
            )
    final = orchestrator.invoke(
        TaskState(task=task, require_approval=require_approval, tier=chosen_tier)
    )
    state = final if isinstance(final, TaskState) else TaskState.model_validate(final)
    if state.agent is None:
        raise RuntimeError("Orchestrator finished without choosing an agent.")
    return TaskResponse(
        task=state.task,
        agent=state.agent,
        result=state.result,
        status=state.status,
        approval_id=state.approval_id,
    )
