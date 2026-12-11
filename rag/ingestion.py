"""Document Ingestion Pipeline: validation, parsing, secret checks, and deduplication."""

from html.parser import HTMLParser
import hashlib
import io
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from core.sec_tools import SECRET_PATTERNS

ALLOWED_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".csv", ".json", ".html", ".htm",
    ".py", ".ts", ".tsx", ".js", ".jsx", ".yml", ".yaml", ".toml",
    ".docx", ".xlsx", ".pdf",
}
MAX_DOC_BYTES = 10 * 1024 * 1024  # 10 MB
_COMPILED_SECRETS = [re.compile(p) for p in SECRET_PATTERNS.values()]


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip = False
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() in ("script", "style"):
            self._skip = True

    def handle_endtag(self, tag):
        if tag.lower() in ("script", "style"):
            self._skip = False

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.parts.append(data.strip())


def _parse_docx_bytes(raw: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    texts = [el.text for el in root.iter() if el.tag.endswith("}t") and el.text]
    return "\n".join(texts)


def _parse_xlsx_bytes(raw: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            shared = ["".join(si.itertext()) for si in sroot]
        lines: list[str] = []
        for name in sorted(zf.namelist()):
            if name.startswith("xl/worksheets/sheet") and name.endswith(".xml"):
                root = ET.fromstring(zf.read(name))
                row_vals = []
                for cell in root.iter():
                    if cell.tag.endswith("}c"):
                        t = cell.attrib.get("t")
                        v_el = next((c for c in cell if c.tag.endswith("}v")), None)
                        if v_el is not None and v_el.text is not None:
                            if t == "s" and v_el.text.isdigit() and int(v_el.text) < len(shared):
                                row_vals.append(shared[int(v_el.text)])
                            else:
                                row_vals.append(v_el.text)
                if row_vals:
                    lines.append(f"[{name}] " + ", ".join(row_vals[:200]))
        return "\n".join(lines)


def _parse_pdf_bytes(raw: bytes) -> str:
    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(io.BytesIO(raw))
        return "\n\n".join(
            f"## Page {i + 1}\n{(page.extract_text() or '').strip()}"
            for i, page in enumerate(reader.pages)
        )
    except Exception:
        # Lightweight fallback for uncompressed/text PDF streams
        text_matches = re.findall(rb"\(([^()]{3,200})\)\s*Tj", raw)
        if text_matches:
            return " ".join(m.decode("latin-1", errors="ignore") for m in text_matches)
        return raw.decode("utf-8", errors="ignore")


def parse_document_bytes(filename: str, raw: bytes) -> tuple[str, str]:
    """Validate and extract clean text from supported document formats."""
    if not raw:
        raise ValueError("Empty file")
    if len(raw) > MAX_DOC_BYTES:
        raise ValueError(f"File exceeds {MAX_DOC_BYTES // (1024 * 1024)} MB limit")

    ext = Path(filename).suffix.lower() or ".txt"
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {ext}")

    if ext == ".docx":
        text = _parse_docx_bytes(raw)
    elif ext == ".xlsx":
        text = _parse_xlsx_bytes(raw)
    elif ext == ".pdf":
        text = _parse_pdf_bytes(raw)
    elif ext in (".html", ".htm"):
        parser = _HTMLTextExtractor()
        parser.feed(raw.decode("utf-8", errors="ignore"))
        text = "\n".join(parser.parts)
    elif ext == ".json":
        obj = json.loads(raw.decode("utf-8"))
        text = json.dumps(obj, indent=2)
    else:
        text = raw.decode("utf-8", errors="ignore")

    clean = re.sub(r"\r\n?", "\n", text).strip()
    for pat in _COMPILED_SECRETS:
        if pat.search(clean):
            raise ValueError("Document contains potential secret/API key and was blocked by ingestion policy")
    return ext, clean


def compute_content_hash(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8", errors="ignore")).hexdigest()[:24]
