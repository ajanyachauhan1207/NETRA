"""Vision agent: analyzes images, screenshots, charts, and PDF documents."""

from core.agent import BaseAgent
from core.models import TaskState
from core.vision_tools import (
    analyze_audio,
    analyze_visual,
    extract_structured_table,
    inspect_visual_metadata,
    list_visual_files,
)


class VisionAgent(BaseAgent):
    name = "vision"
    max_steps = 8
    system_prompt = (
        "You are NETRA Vision, a multimodal intelligence specialist. "
        "Workflow: list_visual_files, inspect_visual_metadata, then analyze_visual "
        "(or extract_structured_table for tables/forms/receipts, or analyze_audio "
        "for .mp3/.wav/.m4a/.ogg files). "
        "Extract text (OCR), tables, chart data, audio transcripts, and error "
        "messages into clear structured output. Never invent content that was not "
        "observed in tool output."
    )


_agent = VisionAgent(
    tools=[
        list_visual_files,
        inspect_visual_metadata,
        analyze_visual,
        extract_structured_table,
        analyze_audio,
    ]
)


def run(state: TaskState) -> dict[str, str]:
    result = _agent.run(state.task, require_approval=state.require_approval, tier=state.tier)
    for s in result.steps:
        print(f"[{s.kind}] {s.name}: {s.data[:100]}")
    return {"agent": "vision", "result": result.answer}
