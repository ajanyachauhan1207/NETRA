"""Persistent Vector & Document Store backed by SQLite/PostgreSQL (+ optional Qdrant)."""

from contextlib import contextmanager
import json
from pathlib import Path
import threading
import uuid
import numpy as np

from core.config import get_settings
from core.db import connect
from rag.chunking import chunk_document
from rag.embeddings import get_embedding_service
from rag.ingestion import compute_content_hash, parse_document_bytes
from rag.schemas import ChunkMetadata, ChunkRecord, DocumentRecord, KnowledgeNamespace

DB_PATH = Path("memory") / "netra.db"
_SCHEMA_READY = False
_LOCK = threading.Lock()


@contextmanager
def _conn():
    global _SCHEMA_READY
    with connect(DB_PATH) as db:
        if not _SCHEMA_READY:
            with _LOCK:
                if not _SCHEMA_READY:
                    db.execute(
                        """CREATE TABLE IF NOT EXISTS rag_documents (
                            doc_id TEXT PRIMARY KEY,
                            filename TEXT NOT NULL,
                            doc_type TEXT NOT NULL,
                            namespace TEXT NOT NULL,
                            content_hash TEXT NOT NULL,
                            version INTEGER NOT NULL,
                            chunk_count INTEGER NOT NULL,
                            bytes INTEGER NOT NULL,
                            status TEXT NOT NULL,
                            tags_json TEXT NOT NULL,
                            source_location TEXT NOT NULL,
                            created_at TEXT NOT NULL
                        )"""
                    )
                    db.execute(
                        """CREATE TABLE IF NOT EXISTS rag_chunks (
                            chunk_id TEXT PRIMARY KEY,
                            doc_id TEXT NOT NULL,
                            namespace TEXT NOT NULL,
                            text TEXT NOT NULL,
                            metadata_json TEXT NOT NULL,
                            embedding_json TEXT NOT NULL,
                            tokens INTEGER NOT NULL
                        )"""
                    )
                    db.execute("CREATE INDEX IF NOT EXISTS idx_rag_chunks_ns ON rag_chunks(namespace)")
                    db.execute("CREATE INDEX IF NOT EXISTS idx_rag_chunks_doc ON rag_chunks(doc_id)")
                    _SCHEMA_READY = True
        yield db


class PersistentRAGStore:
    """Thread-safe persistent RAG store supporting incremental indexing, deletion, and vector search."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._version = 1
        self._embedder = get_embedding_service()

    @property
    def version(self) -> int:
        with self._lock:
            return self._version

    def ingest_bytes(
        self,
        *,
        filename: str,
        raw: bytes,
        namespace: KnowledgeNamespace = "knowledge_rag",
        tags: list[str] | None = None,
        source_location: str = "",
        chunk_chars: int = 900,
        overlap: int = 140,
    ) -> tuple[DocumentRecord, bool]:
        """Ingest or incrementally update a document. Returns (DocumentRecord, is_duplicate)."""
        ext, clean_text = parse_document_bytes(filename, raw)
        if not clean_text:
            raise ValueError("No readable text content found in document")
        chash = compute_content_hash(clean_text)

        with _conn() as db:
            existing = db.execute(
                "SELECT doc_id, version, chunk_count, created_at FROM rag_documents WHERE filename = ? AND namespace = ? AND status = 'indexed'",
                (filename, namespace),
            ).fetchone()
            if existing:
                old_id, old_ver, old_cnt, old_ts = existing
                old_hash_row = db.execute(
                    "SELECT content_hash FROM rag_documents WHERE doc_id = ?", (old_id,)
                ).fetchone()
                if old_hash_row and old_hash_row[0] == chash:
                    return (
                        DocumentRecord(
                            doc_id=old_id,
                            filename=filename,
                            doc_type=ext,
                            namespace=namespace,
                            content_hash=chash,
                            version=old_ver,
                            chunk_count=old_cnt,
                            bytes=len(raw),
                            tags=tags or [],
                            source_location=source_location or filename,
                            created_at=old_ts,
                        ),
                        True,
                    )
                doc_id = old_id
                version = int(old_ver) + 1
                db.execute("DELETE FROM rag_chunks WHERE doc_id = ?", (doc_id,))
            else:
                doc_id = uuid.uuid4().hex[:12]
                version = 1

        chunks = chunk_document(
            doc_id=doc_id,
            filename=filename,
            doc_type=ext,
            text=clean_text,
            namespace=namespace,
            version=version,
            tags=tags,
            source_location=source_location or filename,
            chunk_chars=chunk_chars,
            overlap=overlap,
        )
        vecs = self._embedder.embed_texts([c.text for c in chunks])
        doc = DocumentRecord(
            doc_id=doc_id,
            filename=filename,
            doc_type=ext,
            namespace=namespace,
            content_hash=chash,
            version=version,
            chunk_count=len(chunks),
            bytes=len(raw),
            tags=tags or [],
            source_location=source_location or filename,
        )

        with _conn() as db:
            db.execute(
                """INSERT INTO rag_documents
                (doc_id, filename, doc_type, namespace, content_hash, version, chunk_count, bytes, status, tags_json, source_location, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (doc_id) DO UPDATE SET
                    content_hash = EXCLUDED.content_hash,
                    version = EXCLUDED.version,
                    chunk_count = EXCLUDED.chunk_count,
                    bytes = EXCLUDED.bytes,
                    status = 'indexed',
                    tags_json = EXCLUDED.tags_json""",
                (
                    doc.doc_id, doc.filename, doc.doc_type, doc.namespace,
                    doc.content_hash, doc.version, doc.chunk_count, doc.bytes,
                    doc.status, json.dumps(doc.tags), doc.source_location, doc.created_at,
                ),
            )
            for c, vec in zip(chunks, vecs):
                db.execute(
                    "INSERT INTO rag_chunks (chunk_id, doc_id, namespace, text, metadata_json, embedding_json, tokens) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (c.chunk_id, doc_id, namespace, c.text, c.metadata.model_dump_json(), json.dumps(vec), c.tokens),
                )

        # Optional Qdrant mirror when configured & package is installed
        if get_settings().qdrant_url:
            try:
                from qdrant_client import QdrantClient
                from qdrant_client.models import Distance, PointStruct, VectorParams

                qc = QdrantClient(url=get_settings().qdrant_url)
                col = f"netra_rag_{namespace}"
                if col not in {c.name for c in qc.get_collections().collections} and vecs:
                    qc.create_collection(collection_name=col, vectors_config=VectorParams(size=len(vecs[0]), distance=Distance.COSINE))
                qc.upsert(
                    collection_name=col,
                    points=[
                        PointStruct(id=c.chunk_id, vector=v, payload={"doc_id": doc_id, "text": c.text, **c.metadata.model_dump()})
                        for c, v in zip(chunks, vecs)
                    ],
                )
            except Exception:
                pass

        with self._lock:
            self._version += 1
        return doc, False

    def list_documents(self, namespace: KnowledgeNamespace | None = None) -> list[DocumentRecord]:
        with _conn() as db:
            if namespace:
                rows = db.execute(
                    "SELECT doc_id, filename, doc_type, namespace, content_hash, version, chunk_count, bytes, status, tags_json, source_location, created_at FROM rag_documents WHERE namespace = ? AND status != 'deleted' ORDER BY created_at DESC",
                    (namespace,),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT doc_id, filename, doc_type, namespace, content_hash, version, chunk_count, bytes, status, tags_json, source_location, created_at FROM rag_documents WHERE status != 'deleted' ORDER BY created_at DESC"
                ).fetchall()
        return [
            DocumentRecord(
                doc_id=r[0], filename=r[1], doc_type=r[2], namespace=r[3],
                content_hash=r[4], version=r[5], chunk_count=r[6], bytes=r[7],
                status=r[8], tags=json.loads(r[9] or "[]"), source_location=r[10], created_at=r[11],
            )
            for r in rows
        ]

    def delete_document(self, doc_id: str) -> bool:
        with _conn() as db:
            cur = db.execute("UPDATE rag_documents SET status = 'deleted' WHERE doc_id = ?", (doc_id,))
            db.execute("DELETE FROM rag_chunks WHERE doc_id = ?", (doc_id,))
        with self._lock:
            self._version += 1
        return bool(cur.rowcount and cur.rowcount > 0)

    def load_chunks(self, namespaces: list[KnowledgeNamespace] | None = None) -> list[tuple[ChunkRecord, list[float]]]:
        with _conn() as db:
            if namespaces:
                placeholders = ",".join("?" for _ in namespaces)
                rows = db.execute(
                    f"SELECT chunk_id, text, metadata_json, embedding_json, tokens FROM rag_chunks WHERE namespace IN ({placeholders})",
                    tuple(namespaces),
                ).fetchall()
            else:
                rows = db.execute("SELECT chunk_id, text, metadata_json, embedding_json, tokens FROM rag_chunks").fetchall()
        out: list[tuple[ChunkRecord, list[float]]] = []
        for r in rows:
            meta = ChunkMetadata.model_validate_json(r[2])
            out.append((ChunkRecord(chunk_id=r[0], text=r[1], metadata=meta, tokens=r[4]), json.loads(r[3])))
        return out

    def vector_search(
        self,
        query: str,
        *,
        top_k: int = 8,
        namespaces: list[KnowledgeNamespace] | None = None,
    ) -> list[tuple[ChunkRecord, float]]:
        items = self.load_chunks(namespaces)
        if not items:
            return []
        q_vec = np.array(self._embedder.embed_texts([query])[0], dtype=np.float32)
        q_norm = float(np.linalg.norm(q_vec)) + 1e-9
        scored: list[tuple[ChunkRecord, float]] = []
        for chunk, vec in items:
            if not vec or len(vec) != len(q_vec):
                continue
            v = np.array(vec, dtype=np.float32)
            sim = float(np.dot(q_vec, v) / (q_norm * (float(np.linalg.norm(v)) + 1e-9)))
            scored.append((chunk, round(sim, 4)))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]


_DEFAULT_RAG_STORE = PersistentRAGStore()


def get_rag_store() -> PersistentRAGStore:
    return _DEFAULT_RAG_STORE
