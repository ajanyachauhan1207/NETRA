"""Typed contracts for NETRA Hybrid Agentic RAG & Knowledge Intelligence."""

from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field

KnowledgeNamespace = Literal["conversation_memory", "knowledge_rag", "project_rag"]


class ChunkMetadata(BaseModel):
    doc_id: str
    filename: str
    doc_type: str
    namespace: KnowledgeNamespace = "knowledge_rag"
    section: str = ""
    page: int | None = None
    chunk_index: int = 0
    parent_chunk_id: str | None = None
    version: int = 1
    tags: list[str] = Field(default_factory=list)
    source_location: str = ""
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ChunkRecord(BaseModel):
    chunk_id: str
    text: str
    metadata: ChunkMetadata
    tokens: int = 0


class DocumentRecord(BaseModel):
    doc_id: str
    filename: str
    doc_type: str
    namespace: KnowledgeNamespace = "knowledge_rag"
    content_hash: str
    version: int = 1
    chunk_count: int = 0
    bytes: int = 0
    status: Literal["indexed", "failed", "deleted"] = "indexed"
    tags: list[str] = Field(default_factory=list)
    source_location: str = ""
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class CitationRef(BaseModel):
    doc_id: str
    filename: str
    section: str = ""
    page: int | None = None
    excerpt: str
    url: str | None = None
    score: float = 0.0
    namespace: str = "knowledge_rag"


class RAGQueryDecision(BaseModel):
    should_retrieve: bool
    reason: str
    namespaces: list[KnowledgeNamespace] = Field(default_factory=list)
    use_graph: bool = False
    use_web: bool = False
    subqueries: list[str] = Field(default_factory=list)


class RAGResponse(BaseModel):
    query: str
    decision: RAGQueryDecision
    chunks_retrieved: int = 0
    iterations_used: int = 0
    retrieval_method: str = "bypassed"
    sufficient_evidence: bool = True
    citations: list[CitationRef] = Field(default_factory=list)
    compressed_context: str = ""
    latency_ms: float = 0.0
    cache_hit: bool = False
    graph_hits: list[dict[str, Any]] = Field(default_factory=list)
