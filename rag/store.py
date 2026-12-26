"""From-scratch vector store: a list of (chunk_text, embedding, metadata) tuples,
persisted to disk as JSON. No vector DB framework, following the "make your own RAG" approach."""

import json
from pathlib import Path

VECTOR_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "vector_db.json"


def save_vector_db(entries: list[dict]) -> None:
    VECTOR_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(VECTOR_DB_PATH, "w", encoding="utf8") as f:
        json.dump(entries, f)


def load_vector_db() -> list[dict]:
    if not VECTOR_DB_PATH.exists():
        return []
    with open(VECTOR_DB_PATH, "r", encoding="utf8") as f:
        return json.load(f)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(y * y for y in b) ** 0.5
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def retrieve(query_embedding: list[float], entries: list[dict], top_n: int = 5) -> list[dict]:
    scored = [
        {**entry, "similarity": cosine_similarity(query_embedding, entry["embedding"])}
        for entry in entries
    ]
    scored.sort(key=lambda x: x["similarity"], reverse=True)
    return scored[:top_n]
