"""Base agent: plan, call tools, observe, repeat."""

import time
from dataclasses import dataclass, field
from typing import Callable

from google.genai import types
from core.llm import generate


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


class BaseAgent:
    name = "base"
    system_prompt = "You are a helpful agent."
    max_steps = 8

    def __init__(self, tools: list[Callable] | None = None):
        self.tools = {t.__name__: t for t in (tools or [])}

    def _call_tool(self, name: str, args: dict) -> str:
        if name not in self.tools:
            return f"Unknown tool: {name}"
        try:
            return str(self.tools[name](**args))
        except Exception as e:
            return f"Tool error: {e}"

    def run(self, task: str) -> AgentResult:
        start = time.time()
        steps: list[Step] = []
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
            calls = resp.function_calls
            if not calls:
                text = resp.text or ""
                steps.append(Step("final", self.name, text))
                return AgentResult(text, steps, time.time() - start)

            contents.append(resp.candidates[0].content)
            parts = []
            for call in calls:
                args = dict(call.args or {})
                steps.append(Step("tool_call", call.name, str(args)))
                out = self._call_tool(call.name, args)
                steps.append(Step("tool_result", call.name, out[:300]))
                parts.append(
                    types.Part.from_function_response(
                        name=call.name, response={"result": out}
                    )
                )
            contents.append(types.Content(role="user", parts=parts))

        return AgentResult("Stopped: max steps reached.", steps, time.time() - start)