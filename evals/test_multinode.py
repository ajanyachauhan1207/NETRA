"""Deterministic tests for PostgreSQL and Qdrant + dense embeddings backends."""

import os
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from core import db, memory


def main() -> None:
    results: list[tuple[str, bool]] = []

    # 1. PostgreSQL detection and SQL placeholder adaptation
    with patch.dict(os.environ, {"NETRA_DATABASE_URL": "postgresql://u:p@host:5432/db"}):
        results.append(("detects postgresql://", db.is_postgres() is True))
    with patch.dict(os.environ, {"NETRA_DATABASE_URL": ""}):
        results.append(("empty URL uses SQLite", db.is_postgres() is False))
    results.append(("adapts ? to %s for postgres", db._adapt_sql("SELECT * FROM t WHERE id = ?", True) == "SELECT * FROM t WHERE id = %s"))

    # 2. Mocked psycopg connection & transaction handling
    executed = []
    committed = []

    class FakeCursor:
        rowcount = 1
        def execute(self, q, params=()):
            executed.append((q, params))
        def executemany(self, q, seq):
            executed.append((q, list(seq)))
        def fetchone(self):
            return ("id1",)
        def fetchall(self):
            return [("id1",)]

    class FakeConn:
        def cursor(self):
            return FakeCursor()
        def commit(self):
            committed.append("commit")
        def rollback(self):
            committed.append("rollback")
        def close(self):
            committed.append("close")

    fake_psycopg = ModuleType("psycopg")
    fake_psycopg.connect = lambda url: FakeConn()
    with patch.dict(sys.modules, {"psycopg": fake_psycopg}), patch.dict(
        os.environ, {"NETRA_DATABASE_URL": "postgresql://u:p@host:5432/db"}
    ):
        with db.connect() as session:
            session.execute("SELECT * FROM jobs WHERE job_id = ?", ("abc",))
    results.append(("postgres executes %s query", executed == [("SELECT * FROM jobs WHERE job_id = %s", ("abc",))]))
    results.append(("postgres commits and closes", committed == ["commit", "close"]))

    # 3. Mocked Qdrant + dense embeddings in core/memory.py
    stored = {}

    class FakePointStruct:
        def __init__(self, id, vector, payload):
            self.id = id
            self.vector = vector
            self.payload = payload

    class FakeQdrantModels(ModuleType):
        PointStruct = FakePointStruct
        FieldCondition = lambda key, match: ("cond", key, match)
        Filter = lambda must: ("filter", must)
        MatchAny = lambda any: ("any", any)

    fake_qc = ModuleType("qdrant_client")
    fake_qc_models = FakeQdrantModels("qdrant_client.models")

    class FakeClient:
        def retrieve(self, collection_name, ids):
            return [SimpleNamespace(id=i) for i in ids if i in stored]

        def upsert(self, collection_name, points):
            for p in points:
                stored[p.id] = p

        def query_points(self, collection_name, query, limit, query_filter=None):
            pts = [
                SimpleNamespace(score=0.91, payload=p.payload)
                for p in list(stored.values())[:limit]
            ]
            return SimpleNamespace(points=pts)

        def scroll(self, collection_name, limit=256, offset=None):
            return [SimpleNamespace(payload=p.payload) for p in stored.values()], None

    with patch.dict(
        sys.modules, {"qdrant_client": fake_qc, "qdrant_client.models": fake_qc_models}
    ), patch.dict(os.environ, {"NETRA_QDRANT_URL": "http://qdrant:6333"}), patch.object(
        memory, "_qdrant", return_value=FakeClient()
    ), patch.object(memory, "_embed", side_effect=lambda texts: [[0.1, 0.2, 0.3] for _ in texts]):
        added1 = memory.add("Qdrant stores dense vectors for NETRA.", kind="knowledge", source="doc.md")
        added2 = memory.add("Qdrant stores dense vectors for NETRA.", kind="knowledge", source="doc.md")
        hits = memory.search("dense vectors")
        st = memory.stats_dict()

    results.append(("qdrant add stores new chunk", added1 == 1))
    results.append(("qdrant add deduplicates existing chunk", added2 == 0))
    results.append(("qdrant search returns dense match", len(hits) == 1 and hits[0]["score"] == 0.91))
    results.append(("qdrant stats_dict counts by kind", st == {"knowledge": 1}))

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
