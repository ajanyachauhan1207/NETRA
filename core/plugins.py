"""Dynamic Plugin & Custom Agent Registry (plugins/)."""

import importlib.util
import re
from pathlib import Path
from types import SimpleNamespace

from core.agent import BaseAgent
from core.models import TaskState

PLUGINS_DIR = Path("plugins")
_CORE_NAMES = {"research", "code", "data", "ml", "vision", "deploy", "security", "eval"}
_NAME_RX = re.compile(r"^[a-z][a-z0-9_-]{1,23}$")
_REGISTRY: dict[str, dict] = {}
_LOADED = False


def _build_plugin_module(meta: dict, mod) -> SimpleNamespace:
    if callable(getattr(mod, "run", None)) and hasattr(mod, "_agent"):
        return mod

    name = meta["name"]
    tools = list(meta.get("tools") or [])
    prompt = str(meta.get("system_prompt") or f"You are NETRA {meta.get('label', name)}.")

    class _PluginAgent(BaseAgent):
        pass

    _PluginAgent.name = name
    _PluginAgent.system_prompt = prompt
    _PluginAgent.max_steps = int(meta.get("max_steps", 8))
    agent_inst = _PluginAgent(tools=tools)

    def _run(state: TaskState) -> dict:
        res = agent_inst.run(
            state.task,
            require_approval=state.require_approval,
            tier=state.tier,
        )
        for s in res.steps:
            print(f"[{s.kind}] {s.name}: {s.data[:100]}")
        return {
            "agent": name,
            "result": res.answer,
            "status": res.status,
            "approval_id": res.approval_id,
        }

    return SimpleNamespace(run=_run, _agent=agent_inst)


def load_plugins(plugins_dir: Path | None = None) -> dict[str, dict]:
    """Scan plugins/ and register valid custom agent plugins."""
    global _LOADED
    target_dir = plugins_dir or PLUGINS_DIR
    _REGISTRY.clear()
    if target_dir.is_dir():
        for py in sorted(target_dir.glob("*.py")):
            if py.name.startswith("_"):
                continue
            spec = importlib.util.spec_from_file_location(f"netra_plugin_{py.stem}", py)
            if spec is None or spec.loader is None:
                continue
            mod = importlib.util.module_from_spec(spec)
            try:
                spec.loader.exec_module(mod)
            except Exception as e:
                print(f"[plugins] failed loading {py.name}: {e}")
                continue
            meta = getattr(mod, "PLUGIN_META", None)
            if not isinstance(meta, dict):
                continue
            name = str(meta.get("name") or py.stem).strip().lower()
            if not _NAME_RX.match(name) or name in _CORE_NAMES:
                continue
            wrapped = _build_plugin_module({**meta, "name": name}, mod)
            _REGISTRY[name] = {
                "name": name,
                "label": str(meta.get("label") or name.title()),
                "parent": str(meta.get("parent") or "").strip().lower() or None,
                "description": str(meta.get("description") or "Custom plugin agent"),
                "about": str(meta.get("about") or meta.get("description") or ""),
                "keywords": [str(k).lower() for k in (meta.get("keywords") or [])],
                "chips": [str(c) for c in (meta.get("chips") or [])],
                "tools": [t.__name__ for t in (meta.get("tools") or [])],
                "module": wrapped,
                "file": py.name,
            }
    _LOADED = True
    return _REGISTRY


def _ensure_loaded() -> None:
    if not _LOADED:
        load_plugins()


def list_plugins() -> list[dict]:
    """Return metadata for all loaded plugins (JSON-safe)."""
    _ensure_loaded()
    return [
        {k: v for k, v in item.items() if k != "module"}
        for item in _REGISTRY.values()
    ]


def get_plugin_module(name: str):
    """Return the runnable module wrapper for a loaded plugin, or None."""
    _ensure_loaded()
    item = _REGISTRY.get(name)
    return item["module"] if item else None


def plugin_names() -> tuple[str, ...]:
    _ensure_loaded()
    return tuple(_REGISTRY.keys())


def match_plugin_keyword(text: str) -> str | None:
    """Return matching plugin name if any plugin keyword appears in text."""
    _ensure_loaded()
    low = text.lower()
    for name, item in _REGISTRY.items():
        if any(kw in low for kw in item["keywords"]):
            return name
    return None
