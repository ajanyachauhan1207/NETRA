"""Base agent: plan, call tools, observe, repeat. Every run is logged."""

import time
from dataclasses import dataclass, field
from typing import Callable

from google.genai import types

from core.llm import generate
from core.trace import log_run

_ERROR_PREFIXES = (
    "Tool error",
    "Unknown tool",
    "Search error",
    "Search failed",
    "Fetch error",
    "Error:",
)


@dataclass
class Step:
    kind: str  # tool_call | tool_result | final
    name: str
    data: str


@dataclass
class AgentResult:
    answer: str
    steps: list[Step] = field(default_factory=list)
    seconds: float = 0.0
    tokens: int = 0
    tool_errors: int = 0


def _is_error(out: str) -> bool:
    if out.startswith(_ERROR_PREFIXES):
        return True
    return out.startswith("exit=") and not out.startswith("exit=0")


class BaseAgent:
    name = "base"
    system_prompt = "You are a helpful agent."
    max_steps = 8

    def __init__(self, tools: list[Callable] | None = None):
        self.tools = {t.__name__: t for t in (tools or [])}
        self.last_result = None

    def _call_tool(self, name: str, args: dict) -> str:
        if name not in self.tools:
            return f"Unknown tool: {name}"
        try:
            return str(self.tools[name](**args))
        except Exception as e:
            return f"Tool error: {e}"

    def _finish(self, task, answer, steps, start, tokens, errors):
        result = AgentResult(
            answer=answer,
            steps=steps,
            seconds=time.time() - start,
            tokens=tokens,
            tool_errors=errors,
        )
        self.last_result = result
        log_run(self.name, task, result)
        return result

    def run(self, task: str) -> AgentResult:
        start = time.time()
        steps: list[Step] = []
        tokens = errors = 0
        config = types.GenerateContentConfig(
            system_instruction=self.system_prompt,
            tools=list(self.tools.values()) or None,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                disable=True
            ),
        )
        contents = [types.Content(role="user", parts=[types.Part(text=task)])]

        for _ in range(self.max_steps):
            resp = generate(contents, config)
            usage = getattr(resp, "usage_metadata", None)
            tokens += int(getattr(usage, "total_token_count", 0) or 0)
            calls = resp.function_calls
            if not calls:
                text = resp.text or ""
                steps.append(Step("final", self.name, text))
                return self._finish(task, text, steps, start, tokens, errors)

            contents.append(resp.candidates[0].content)
            parts = []
            for call in calls:
                args = dict(call.args or {})
                steps.append(Step("tool_call", call.name, str(args)))
                out = self._call_tool(call.name, args)
                errors += _is_error(out)
                steps.append(Step("tool_result", call.name, out[:12000]))
                parts.append(
                    types.Part.from_function_response(
                        name=call.name, response={"result": out}
                    )
                )
            contents.append(types.Content(role="user", parts=parts))

        return self._finish(
            task, "Stopped: max steps reached.", steps, start, tokens, errors
        )
