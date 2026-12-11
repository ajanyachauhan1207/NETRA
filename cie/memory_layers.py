"""Three-layer isolated, thread-safe, credential-scrubbed memory for CIE."""

import hashlib
import re
import threading
import time
from typing import Any

from core.sec_tools import SECRET_PATTERNS
from cie.schemas import (
    AgentContextProfile,
    AgentHandoff,
    ContextCategory,
    ContextItem,
    MemoryLayer,
    estimate_tokens,
)

_ENV_ASSIGN_RE = re.compile(r"(?i)\b([A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL)[A-Z0-9_]*)\s*=\s*([^\s'\"`]+)")
_COMPILED_SECRETS = [re.compile(p) for p in SECRET_PATTERNS.values()]


def scrub_credentials(text: str) -> str:
    """Redact potential API keys, tokens, or secrets before storing/passing context."""
    if not text:
        return ""
    cleaned = text
    for pat in _COMPILED_SECRETS:
        cleaned = pat.sub("[REDACTED_SECRET]", cleaned)
    cleaned = _ENV_ASSIGN_RE.sub(r"\1=[REDACTED]", cleaned)
    return cleaned


def _make_item(
    *,
    layer: MemoryLayer,
    category: ContextCategory,
    source: str,
    content: str,
    version: int,
    metadata: dict[str, Any] | None = None,
) -> ContextItem:
    safe = scrub_credentials(content.strip())
    h = hashlib.sha256(f"{layer}:{category}:{safe}".encode("utf-8", errors="ignore")).hexdigest()[:16]
    return ContextItem(
        item_id=f"{layer}_{category}_{h[:8]}",
        category=category,
        layer=layer,
        source=source,
        content=safe,
        tokens=estimate_tokens(safe),
        content_hash=h,
        version=version,
        metadata=metadata or {},
    )


class ContextMemoryStore:
    """Concurrent-safe 3-layer memory store with version-aware invalidation."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._version = 1
        self._global: dict[str, ContextItem] = {}
        self._agent: dict[str, list[ContextItem]] = {}
        self._task: dict[str, list[ContextItem]] = {}
        self._handoffs: dict[str, list[AgentHandoff]] = {}
        self._seed_defaults()

    def _seed_defaults(self) -> None:
        self._global["arch"] = _make_item(
            layer="global",
            category="architecture",
            source="netra_core",
            content="NETRA modular platform: FastAPI (api/main.py), LangGraph orchestrator (core/orchestrator.py), 7 specialist agents (research, code, data, ml, vision, deploy, security), workspace-sandboxed tools.",
            version=1,
        )
        self._global["constraints"] = _make_item(
            layer="global",
            category="constraints",
            source="netra_policies",
            content="All file writes must stay inside workspace/; sensitive tools require approval when enabled; never fabricate numbers, URLs, or credentials.",
            version=1,
        )
        self._global["security_policy"] = _make_item(
            layer="global",
            category="security_policy",
            source="netra_rbac",
            content="RBAC roles: viewer < runner < admin. Child processes strip KEY/TOKEN/SECRET/PASSWORD/CREDENTIAL env vars. SSRF guard blocks private/loopback URLs.",
            version=1,
        )

    @property
    def version(self) -> int:
        with self._lock:
            return self._version

    def _can_write(self, profile: AgentContextProfile | None, layer: MemoryLayer) -> bool:
        if profile is None:
            return True
        return profile.memory_permissions.get(layer) == "read_write"

    def _can_read(self, profile: AgentContextProfile | None, layer: MemoryLayer) -> bool:
        if profile is None:
            return True
        return profile.memory_permissions.get(layer, "none") in ("read", "read_write")

    def set_global(
        self,
        key: str,
        category: ContextCategory,
        content: str,
        source: str = "system",
        profile: AgentContextProfile | None = None,
    ) -> ContextItem:
        if not self._can_write(profile, "global"):
            raise PermissionError(f"Agent '{profile.agent_id}' lacks write permission for global memory")
        with self._lock:
            self._version += 1
            item = _make_item(layer="global", category=category, source=source, content=content, version=self._version)
            self._global[key] = item
            return item

    def add_agent_memory(
        self,
        agent_id: str,
        category: ContextCategory,
        content: str,
        source: str = "agent",
        profile: AgentContextProfile | None = None,
        max_items: int = 40,
    ) -> ContextItem:
        if not self._can_write(profile, "agent"):
            raise PermissionError(f"Agent '{profile.agent_id}' lacks write permission for agent memory")
        with self._lock:
            self._version += 1
            item = _make_item(layer="agent", category=category, source=source, content=content, version=self._version)
            bucket = self._agent.setdefault(agent_id, [])
            bucket.append(item)
            if len(bucket) > max_items:
                del bucket[0 : len(bucket) - max_items]
            return item

    def add_task_memory(
        self,
        task_id: str,
        category: ContextCategory,
        content: str,
        source: str = "task",
        profile: AgentContextProfile | None = None,
        max_items: int = 50,
    ) -> ContextItem:
        if not self._can_write(profile, "task"):
            raise PermissionError(f"Agent '{profile.agent_id}' lacks write permission for task memory")
        with self._lock:
            self._version += 1
            item = _make_item(
                layer="task",
                category=category,
                source=source,
                content=content,
                version=self._version,
                metadata={"ts": time.time()},
            )
            bucket = self._task.setdefault(task_id, [])
            bucket.append(item)
            if len(bucket) > max_items:
                del bucket[0 : len(bucket) - max_items]
            return item

    def add_handoff(self, handoff: AgentHandoff) -> None:
        with self._lock:
            self._version += 1
            safe = handoff.model_copy(
                update={
                    "key_findings": [scrub_credentials(f) for f in handoff.key_findings],
                    "constraints": [scrub_credentials(c) for c in handoff.constraints],
                    "unresolved_questions": [scrub_credentials(q) for q in handoff.unresolved_questions],
                    "version": self._version,
                }
            )
            self._handoffs.setdefault(handoff.task_id, []).append(safe)

    def read_layers(
        self,
        *,
        task_id: str,
        agent_id: str,
        profile: AgentContextProfile,
    ) -> tuple[list[ContextItem], list[AgentHandoff]]:
        with self._lock:
            items: list[ContextItem] = []
            if self._can_read(profile, "global"):
                items.extend(self._global.values())
            if self._can_read(profile, "agent"):
                items.extend(self._agent.get(agent_id, []))
            if self._can_read(profile, "task"):
                items.extend(self._task.get(task_id, []))
            handoffs = list(self._handoffs.get(task_id, [])) if self._can_read(profile, "task") else []
            return [i.model_copy() for i in items], [h.model_copy() for h in handoffs]

    def clear_task(self, task_id: str) -> None:
        with self._lock:
            self._task.pop(task_id, None)
            self._handoffs.pop(task_id, None)
            self._version += 1


_DEFAULT_MEMORY_STORE = ContextMemoryStore()


def get_memory_store() -> ContextMemoryStore:
    """Return the process-wide thread-safe CIE memory store."""
    return _DEFAULT_MEMORY_STORE
