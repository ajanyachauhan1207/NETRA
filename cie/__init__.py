"""NETRA Context Intelligence Engine (CIE)."""

from cie.memory_layers import ContextMemoryStore, get_memory_store
from cie.metrics import get_cie_metrics
from cie.profiles import get_agent_profile, list_agent_profiles
from cie.router import build_agent_context, build_handoff, expand_agent_context
from cie.schemas import (
    AgentContextProfile,
    AgentHandoff,
    ContextExpansionRequest,
    ContextItem,
    ContextPackage,
)

__all__ = [
    "AgentContextProfile",
    "AgentHandoff",
    "ContextExpansionRequest",
    "ContextItem",
    "ContextMemoryStore",
    "ContextPackage",
    "build_agent_context",
    "build_handoff",
    "expand_agent_context",
    "get_agent_profile",
    "get_cie_metrics",
    "get_memory_store",
    "list_agent_profiles",
]
