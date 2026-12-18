"""Usage: python -m scripts.reindex_embeddings [--force]. Needs GEMINI_API_KEY in .env."""

import sys

from pymongo import MongoClient

from app.ai.embeddings import GeminiEmbedder, reindex
from app.core.config import get_settings

s = get_settings()
if not s.gemini_api_key:
    sys.exit("Set GEMINI_API_KEY in .env first")
with MongoClient(s.mongodb_uri) as client:
    embedder = GeminiEmbedder(
        s.gemini_api_key.get_secret_value(), s.embedding_model, s.embedding_dim
    )
    print(
        f"Embedded {reindex(client[s.mongodb_db_name], embedder, '--force' in sys.argv)} products"
    )
