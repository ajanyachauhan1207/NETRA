"""Lightweight knowledge graph connecting goals, agents, datasets, models, and artifacts."""

import json
import threading
from pathlib import Path

GRAPH_PATH = Path("memory") / "graph.json"
_LOCK = threading.Lock()
_CACHE: dict | None = None


def _load() -> dict:
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    if GRAPH_PATH.is_file():
        try:
            data = json.loads(GRAPH_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "edges" in data:
                _CACHE = data
                return _CACHE
        except json.JSONDecodeError:
            pass
    _CACHE = {"edges": []}
    return _CACHE


def _save(data: dict) -> None:
    global _CACHE
    GRAPH_PATH.parent.mkdir(exist_ok=True)
    tmp = GRAPH_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(GRAPH_PATH)
    _CACHE = data


def add_edge(src: str, relation: str, dst: str, meta: dict | None = None) -> None:
    """Add a directed relationship edge if not already present (thread-safe)."""
    with _LOCK:
        data = _load()
        edge = {"src": src, "relation": relation, "dst": dst, "meta": meta or {}}
        for existing in data["edges"]:
            if (
                existing["src"] == src
                and existing["relation"] == relation
                and existing["dst"] == dst
            ):
                return
        data["edges"].append(edge)
        _save(data)


def neighbors(node: str) -> list[dict]:
    """Return all edges connected to a node."""
    with _LOCK:
        data = _load()
        return [
            e for e in data["edges"] if e["src"] == node or e["dst"] == node
        ]


def summary() -> dict:
    """Return node count, edge count, and recent edges."""
    with _LOCK:
        data = _load()
        edges = data["edges"]
        nodes = {e["src"] for e in edges} | {e["dst"] for e in edges}
        return {"nodes": len(nodes), "edges": len(edges), "recent": edges[-20:]}
