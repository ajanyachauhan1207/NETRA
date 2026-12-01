"""LangGraph orchestrator. Routes each task to one agent."""

from langgraph.graph import END, START, StateGraph

from agents.code import run as run_code
from agents.research import run as run_research
from core.models import AgentName, TaskResponse, TaskState

# Words that send a task to the code agent. Everything else goes to research.
_CODE_HINTS: tuple[str, ...] = (
    "code",
    "implement",
    "function",
    "bug",
    "refactor",
    "script",
)


def choose_agent(state: TaskState) -> AgentName:
    """Pick the next node from the task text."""
    text = state.task.lower()
    if any(hint in text for hint in _CODE_HINTS):
        return "code"
    return "research"


def build_graph():
    """Compile the route -> agent graph."""
    graph = StateGraph(TaskState)
    graph.add_node("research", run_research)
    graph.add_node("code", run_code)
    graph.add_conditional_edges(
        START,
        choose_agent,
        {"research": "research", "code": "code"},
    )
    graph.add_edge("research", END)
    graph.add_edge("code", END)
    return graph.compile()


# One compiled graph for the process.
orchestrator = build_graph()


def run_task(task: str) -> TaskResponse:
    """Run a task through the orchestrator and return the API model."""
    final = orchestrator.invoke(TaskState(task=task))
    state = final if isinstance(final, TaskState) else TaskState.model_validate(final)
    if state.agent is None:
        raise RuntimeError("Orchestrator finished without choosing an agent.")
    return TaskResponse(task=state.task, agent=state.agent, result=state.result)
