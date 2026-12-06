"""Vision tools: list, inspect, and analyze images/PDFs in workspace."""

import json
import mimetypes
import struct

from google.genai import types

from core.llm import generate
from core.tools import WORKSPACE, _safe

_VISUAL_MIME: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".pdf": "application/pdf",
}
_AUDIO_MIME: dict[str, str] = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
}
_MAX_BYTES = 20 * 1024 * 1024


def _image_dimensions(data: bytes, suffix: str) -> tuple[int, int] | None:
    """Read width/height from PNG or GIF headers without external dependencies."""
    if suffix == ".png" and len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", data[16:24])
        return w, h
    if suffix == ".gif" and len(data) >= 10 and data[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack("<HH", data[6:10])
        return w, h
    return None


def list_visual_files() -> str:
    """List supported image and PDF files in the workspace."""
    files = [
        str(p.relative_to(WORKSPACE))
        for p in sorted(WORKSPACE.rglob("*"))
        if p.is_file() and p.suffix.lower() in _VISUAL_MIME
    ]
    return json.dumps({"files": files, "count": len(files)})


def inspect_visual_metadata(path: str) -> str:
    """Return file size, MIME type, and dimensions (when available) for a visual file."""
    target = _safe(path)
    if not target.is_file():
        return f"Error: file not found: {path}"
    suffix = target.suffix.lower()
    if suffix not in _VISUAL_MIME:
        return f"Error: unsupported visual format '{suffix}'"
    data = target.read_bytes()
    info: dict = {
        "file": str(target.relative_to(WORKSPACE)),
        "mime_type": _VISUAL_MIME[suffix],
        "bytes": len(data),
    }
    dims = _image_dimensions(data, suffix)
    if dims:
        info["width"], info["height"] = dims
    return json.dumps(info)


def analyze_visual(
    path: str,
    instruction: str = (
        "Extract all visible text (OCR), tables, chart values, error messages, "
        "and structural details accurately. Do not invent illegible text."
    ),
) -> str:
    """Analyze an image, screenshot, diagram, chart, or PDF in workspace using
    multimodal Gemini."""
    target = _safe(path)
    if not target.is_file():
        return f"Error: file not found: {path}"
    suffix = target.suffix.lower()
    mime = _VISUAL_MIME.get(suffix) or mimetypes.guess_type(target.name)[0]
    if mime not in _VISUAL_MIME.values():
        return f"Error: unsupported visual format '{suffix}'"
    data = target.read_bytes()
    if len(data) > _MAX_BYTES:
        return f"Error: file exceeds {_MAX_BYTES // (1024 * 1024)} MB limit"
    try:
        resp = generate(
            [types.Part.from_bytes(data=data, mime_type=mime), instruction]
        )
        return (resp.text or "").strip() or "No content extracted."
    except Exception as e:
        return f"Error: vision analysis failed: {e}"


def extract_structured_table(path: str) -> str:
    """Extract tables or key-value fields from an image or PDF as structured JSON."""
    return analyze_visual(
        path,
        instruction=(
            "Extract any tables, forms, or key-value fields into clean JSON "
            "(either a list of row objects or a key-value object). Reply with "
            "JSON only if structured data is present; otherwise explain what is visible."
        ),
    )


def analyze_audio(
    path: str,
    instruction: str = "Transcribe the audio accurately and provide a concise summary with action items.",
) -> str:
    """Transcribe or summarize an audio file (.mp3, .wav, .m4a, .ogg) in workspace/."""
    target = _safe(path)
    if not target.is_file():
        return f"Error: file not found: {path}"
    suffix = target.suffix.lower()
    mime = _AUDIO_MIME.get(suffix)
    if not mime:
        return f"Error: unsupported audio format '{suffix}'"
    data = target.read_bytes()
    if len(data) > _MAX_BYTES:
        return f"Error: file exceeds {_MAX_BYTES // (1024 * 1024)} MB limit"
    try:
        resp = generate([types.Part.from_bytes(data=data, mime_type=mime), instruction])
        return (resp.text or "").strip() or "No audio content extracted."
    except Exception as e:
        return f"Error: audio analysis failed: {e}"
