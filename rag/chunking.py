"""Structure-aware chunking: headings, paragraphs, code blocks, and parent-child links."""

import hashlib
import re
from cie.schemas import estimate_tokens
from rag.schemas import ChunkMetadata, ChunkRecord, KnowledgeNamespace

_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+)$")
_CODE_SPLIT_RE = re.compile(r"(?=^(?:def |async def |class |export (?:function|class|const )|function ))", re.M)


def _split_with_overlap(text: str, max_chars: int, overlap: int) -> list[str]:
    clean = text.strip()
    if not clean:
        return []
    if len(clean) <= max_chars:
        return [clean]
    out: list[str] = []
    step = max(80, max_chars - overlap)
    start = 0
    while start < len(clean):
        piece = clean[start : start + max_chars].strip()
        if piece:
            out.append(piece)
        if start + max_chars >= len(clean):
            break
        start += step
    return out


def chunk_document(
    *,
    doc_id: str,
    filename: str,
    doc_type: str,
    text: str,
    namespace: KnowledgeNamespace = "knowledge_rag",
    version: int = 1,
    tags: list[str] | None = None,
    source_location: str = "",
    chunk_chars: int = 900,
    overlap: int = 140,
) -> list[ChunkRecord]:
    """Chunk text preserving headings, code boundaries, and parent-child metadata."""
    is_code = doc_type in (".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java")
    sections: list[tuple[str, str]] = []

    if is_code:
        parts = [p.strip() for p in _CODE_SPLIT_RE.split(text) if p.strip()]
        for idx, p in enumerate(parts):
            first_line = p.splitlines()[0][:80] if p.splitlines() else f"block_{idx}"
            sections.append((first_line, p))
    else:
        cur_heading = "Document"
        buf: list[str] = []
        for line in text.splitlines():
            m = _HEADING_RE.match(line.strip())
            if m:
                if buf:
                    sections.append((cur_heading, "\n".join(buf).strip()))
                    buf = []
                cur_heading = m.group(2).strip()[:100]
            else:
                buf.append(line)
        if buf:
            sections.append((cur_heading, "\n".join(buf).strip()))

    records: list[ChunkRecord] = []
    chunk_idx = 0
    for sec_title, sec_body in sections:
        if not sec_body:
            continue
        parent_id = f"{doc_id}_p_{chunk_idx}"
        pieces = _split_with_overlap(sec_body, chunk_chars, overlap)
        for piece in pieces:
            cid = hashlib.sha256(f"{doc_id}:v{version}:{chunk_idx}:{piece[:64]}".encode()).hexdigest()[:16]
            records.append(
                ChunkRecord(
                    chunk_id=cid,
                    text=piece,
                    tokens=estimate_tokens(piece),
                    metadata=ChunkMetadata(
                        doc_id=doc_id,
                        filename=filename,
                        doc_type=doc_type,
                        namespace=namespace,
                        section=sec_title,
                        chunk_index=chunk_idx,
                        parent_chunk_id=parent_id if len(pieces) > 1 else None,
                        version=version,
                        tags=tags or [],
                        source_location=source_location or filename,
                    ),
                )
            )
            chunk_idx += 1
    return records
