"""Embedding provider, product text and the (re)indexing routine. Sync, so scripts can use it."""

import logging
from datetime import UTC, datetime
from hashlib import sha256
from typing import Protocol

import numpy as np

logger = logging.getLogger(__name__)


class EmbeddingError(Exception):
    pass


class EmbeddingProvider(Protocol):
    model: str

    def embed(self, texts: list[str], task: str) -> list[list[float]]: ...


def normalise(vector: list[float]) -> list[float]:
    arr = np.asarray(vector, dtype=float)
    return (arr / (np.linalg.norm(arr) or 1.0)).tolist()


class GeminiEmbedder:
    def __init__(self, api_key: str, model: str, dim: int) -> None:
        from google import genai

        self.client, self.model, self.dim = genai.Client(api_key=api_key), model, dim

    def embed(self, texts: list[str], task: str) -> list[list[float]]:
        from google.genai import types

        config = types.EmbedContentConfig(task_type=task, output_dimensionality=self.dim)
        for attempt in (1, 2):
            try:
                result = self.client.models.embed_content(
                    model=self.model, contents=texts, config=config
                )
                # Shortened vectors are not unit length, so normalise them here.
                return [normalise(list(e.values or [])) for e in result.embeddings or []]
            except Exception as exc:
                logger.warning("Embedding attempt %d failed: %s", attempt, type(exc).__name__)
        raise EmbeddingError


def product_text(p: dict) -> str:
    specs = ", ".join(
        f"{k.replace('_', ' ')}: {'yes' if v is True else 'no' if v is False else v}"
        for k, v in p["specifications"].items()
        if v is not None
    )
    return (
        f"{p['name']}. {p['brand']} {p['category']}. {p['description']} "
        f"Specs: {specs}. Tags: {', '.join(p['tags'])}"
    )


def reindex(db, embedder: EmbeddingProvider, force: bool = False) -> int:
    """Embeds new or changed products only. Returns how many were embedded."""
    products = list(db.products.find({"active": True}))
    stored = {d["_id"]: d.get("hash") for d in db.product_embeddings.find({}, {"hash": 1})}
    todo = []
    for p in products:
        text = product_text(p)
        digest = sha256(f"{embedder.model}|{text}".encode()).hexdigest()
        if force or stored.get(p["_id"]) != digest:
            todo.append((p["_id"], text, digest))
    for start in range(0, len(todo), 50):
        batch = todo[start : start + 50]
        vectors = embedder.embed([t for _, t, _ in batch], "RETRIEVAL_DOCUMENT")
        if len(vectors) != len(batch):
            raise EmbeddingError
        for (pid, _, digest), vector in zip(batch, vectors, strict=True):
            db.product_embeddings.replace_one(
                {"_id": pid},
                {
                    "vector": vector,
                    "model": embedder.model,
                    "hash": digest,
                    "updated_at": datetime.now(UTC),
                },
                upsert=True,
            )
    live = [p["_id"] for p in products]
    db.product_embeddings.delete_many({"_id": {"$nin": live}})
    return len(todo)
