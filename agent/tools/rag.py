"""In-process MCP tool: RAG over the non-confidential knowledge corpus.

Default backend is **Chroma** (local, zero-config). A ``pgvector`` adapter sits behind the
same ``VectorStore`` interface so we can switch to the production target without changing
callers. Embeddings default to Chroma's built-in MiniLM so the demo works offline; Voyage
and OpenAI are available via env toggles.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from claude_agent_sdk import tool

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "data" / "knowledge"
COLLECTION_NAME = "eng_corpus"


@dataclass
class Passage:
    text: str
    source: str
    score: float


class VectorStore(Protocol):
    def query(self, text: str, k: int) -> list[Passage]: ...
    def upsert(self, docs: list[tuple[str, str]]) -> None: ...  # (id, text)


# --------------------------------------------------------------------------- Chroma


class ChromaStore:
    def __init__(self, persist_dir: Path):
        import chromadb
        from chromadb.config import Settings

        self._client = chromadb.PersistentClient(
            path=str(persist_dir),
            settings=Settings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(name=COLLECTION_NAME)

    def query(self, text: str, k: int) -> list[Passage]:
        res = self._collection.query(query_texts=[text], n_results=k)
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]
        out = []
        for doc, meta, dist in zip(docs, metas, dists):
            out.append(
                Passage(
                    text=doc,
                    source=(meta or {}).get("source", "unknown"),
                    score=1.0 - float(dist),
                )
            )
        return out

    def upsert(self, docs: list[tuple[str, str]]) -> None:
        # docs: list of (source_path, text_chunk)
        ids = [f"{i:06d}" for i in range(len(docs))]
        self._collection.upsert(
            ids=ids,
            documents=[d[1] for d in docs],
            metadatas=[{"source": d[0]} for d in docs],
        )


# --------------------------------------------------------------------------- pgvector adapter


class PgVectorStore:
    """Thin adapter behind the same interface as ChromaStore.

    Not used by default. Sketch is here to make the production target visible: Postgres
    is already on the machine because SysON uses it, so the same corpus can move without
    changing the agent code above.
    """

    def __init__(self, dsn: str):  # pragma: no cover - production path
        try:
            import psycopg  # noqa: F401
        except ImportError as e:
            raise RuntimeError(
                "psycopg not installed. `pip install .[pgvector]` to use this backend."
            ) from e
        self._dsn = dsn

    def query(self, text: str, k: int) -> list[Passage]:  # pragma: no cover
        raise NotImplementedError("pgvector backend is a roadmap adapter, not wired for the demo.")

    def upsert(self, docs: list[tuple[str, str]]) -> None:  # pragma: no cover
        raise NotImplementedError("pgvector backend is a roadmap adapter, not wired for the demo.")


# --------------------------------------------------------------------------- factory + tool


def get_store() -> VectorStore:
    backend = os.environ.get("RAG_BACKEND", "chroma").lower()
    if backend == "pgvector":
        return PgVectorStore(dsn=os.environ["PGVECTOR_DSN"])
    persist_dir = Path(os.environ.get("CHROMA_DIR", "./data/.chroma")).resolve()
    persist_dir.mkdir(parents=True, exist_ok=True)
    return ChromaStore(persist_dir=persist_dir)


@tool(
    "rag_search",
    "Retrieve passages from the public reference corpus (accelerator-driven system overview, "
    "SRF cavity primer, NRC Part 70/30 summary, ASME Y14.5 GD&T primer). Call this BEFORE "
    "invoking the srf-cavity Skill so the geometry parameters are grounded in the primer.",
    {"query": str, "k": int},
)
async def rag_search(args: dict) -> dict:
    query: str = args["query"]
    k: int = int(args.get("k") or 5)
    store = get_store()
    passages = store.query(query, k=k)
    if not passages:
        return {
            "content": [
                {
                    "type": "text",
                    "text": (
                        "No passages indexed yet. Run `make ingest` to load the corpus, "
                        "then retry."
                    ),
                }
            ]
        }
    blocks = [f"[{i + 1}] ({p.source}, score={p.score:.2f})\n{p.text}" for i, p in enumerate(passages)]
    return {"content": [{"type": "text", "text": "\n\n---\n\n".join(blocks)}]}
