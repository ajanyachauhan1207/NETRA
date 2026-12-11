"""Versioned Artifact Management System for passing compact references instead of raw payloads."""

from datetime import datetime, timezone
import hashlib
from pathlib import Path
import threading
from pydantic import BaseModel, Field

ARTIFACT_ROOT = Path("workspace") / "artifacts"


class ArtifactRecord(BaseModel):
    artifact_id: str
    task_id: str
    name: str
    path: str
    version: int = 1
    sha256: str
    bytes: int
    producer_agent: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ArtifactManager:
    """Thread-safe versioned artifact store under workspace/artifacts/."""

    def __init__(self, root: Path | None = None) -> None:
        self._root = (root or ARTIFACT_ROOT).resolve()
        self._lock = threading.RLock()
        self._records: dict[str, ArtifactRecord] = {}
        self._versions: dict[tuple[str, str], int] = {}

    def register_text(
        self,
        *,
        task_id: str,
        name: str,
        content: str,
        producer_agent: str,
    ) -> ArtifactRecord:
        safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in name)[:64] or "artifact.txt"
        data = (content or "").encode("utf-8", errors="ignore")
        digest = hashlib.sha256(data).hexdigest()
        with self._lock:
            ver = self._versions.get((task_id, safe_name), 0) + 1
            self._versions[(task_id, safe_name)] = ver
            task_dir = self._root / task_id
            task_dir.mkdir(parents=True, exist_ok=True)
            target = task_dir / f"v{ver}_{safe_name}"
            target.write_bytes(data)
            aid = f"{task_id}:{safe_name}:v{ver}"
            rec = ArtifactRecord(
                artifact_id=aid,
                task_id=task_id,
                name=safe_name,
                path=str(target),
                version=ver,
                sha256=digest[:16],
                bytes=len(data),
                producer_agent=producer_agent,
            )
            self._records[aid] = rec
            return rec

    def get(self, artifact_id: str) -> ArtifactRecord | None:
        with self._lock:
            return self._records.get(artifact_id)

    def list_for_task(self, task_id: str) -> list[ArtifactRecord]:
        with self._lock:
            return [r.model_copy() for r in self._records.values() if r.task_id == task_id]


_DEFAULT_ARTIFACTS = ArtifactManager()


def get_artifact_manager() -> ArtifactManager:
    return _DEFAULT_ARTIFACTS
