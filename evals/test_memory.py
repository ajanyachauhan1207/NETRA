"""Deterministic checks for shared memory, run in a temp folder."""

import os
import tempfile
from pathlib import Path

from core import memory

FAKE_KEY = "AIza" + "C" * 35


def main() -> None:
    results = []
    start = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        try:
            results.append(("empty memory says so", memory.recall("anything") == "No relevant memory found."))

            n = memory.add("Logistic regression reached 97 percent accuracy on the breast cancer dataset.", "note", "t")
            memory.add("The planner retries a failed step once with feedback.", "note", "t")
            memory.add("Docker sandboxes isolate untrusted code from host secrets.", "note", "t")
            results.append(("add stores a chunk", n == 1))
            results.append(("duplicate not stored twice", memory.add("The planner retries a failed step once with feedback.", "note", "t") == 0))

            hits = memory.search("how accurate was logistic regression")
            results.append(("finds relevant note", bool(hits) and "Logistic" in hits[0]["text"]))
            memory.add("NETRA uses LangGraph for orchestration and FastAPI for the API.", "note", "t")
            results.append(("irrelevant queries return nothing", all(memory.search(q) == [] for q in ["quantum chromodynamics lattice", "recipe for chocolate cake", "weather in paris tomorrow"])))
            para = memory.search("what framework orchestrates agents")
            results.append(("matches word variants", bool(para) and "LangGraph" in para[0]["text"]))
            results.append(("stop-word query is safe", memory.search("the of and") == []))

            before = memory.stats()
            try:
                memory.add(f"key is {FAKE_KEY}")
                refused = False
            except ValueError:
                refused = True
            results.append(("secret refused", refused and memory.stats() == before))

            long = ("word " * 120).strip() + "\n\n" + ("alpha " * 700).strip()
            chunks = memory.chunk_text(long)
            results.append(("chunks respect size", all(len(c) <= memory.CHUNK_CHARS for c in chunks) and len(chunks) >= 4))

            Path("docs").mkdir()
            Path("docs/a.md").write_text("Retrieval augmented generation grounds answers in documents.")
            Path("docs/b.txt").write_text("Qdrant stores vectors for semantic search.")
            Path("docs/leak.md").write_text(f"token {FAKE_KEY}")
            Path("docs/skip.pdf").write_text("ignored")
            msg = memory.ingest_folder("docs")
            results.append(("ingest counts files and skips secrets", msg.startswith("Ingested 3 files") and "1 files skipped" in msg))
            results.append(("ingest blocks folder escape", memory.ingest_folder("..").startswith("Error")))

            docs_only = memory.search("semantic search vectors", kinds={"doc"})
            results.append(("kind filter works", bool(docs_only) and all(h["kind"] == "doc" for h in docs_only)))
            results.append(("recall labels data not instructions", "not instructions" in memory.recall("retrieval documents")))
        finally:
            os.chdir(start)

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")


if __name__ == "__main__":
    main()