"""NETRA Hybrid Agentic RAG & Knowledge Intelligence Package."""

from rag.agentic_rag import (
    agentic_retrieve,
    decide_retrieval,
    evaluate_ingestion_policy,
    extract_and_link_entities,
    index_project_files,
)
from rag.embeddings import get_embedding_service
from rag.retriever import get_hybrid_retriever
from rag.schemas import CitationRef, DocumentRecord, RAGQueryDecision, RAGResponse
from rag.vector_store import get_rag_store

__all__ = [
    "CitationRef",
    "DocumentRecord",
    "RAGQueryDecision",
    "RAGResponse",
    "agentic_retrieve",
    "decide_retrieval",
    "evaluate_ingestion_policy",
    "extract_and_link_entities",
    "get_embedding_service",
    "get_hybrid_retriever",
    "get_rag_store",
    "index_project_files",
]
