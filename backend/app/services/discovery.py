import asyncio
from collections import Counter

import numpy as np

from app.ai import recommender
from app.ai.embeddings import EmbeddingError, EmbeddingProvider
from app.repositories import catalog
from app.repositories.catalog import build_filter, to_record
from app.schemas.catalog import ProductQuery


async def preferences(db, uid: str) -> dict:
    """Derived from the person's own wishlist and orders on each request, never stored."""
    saved = (await db.wishlists.find_one({"_id": uid}) or {}).get("ids", [])
    orders = await db.orders.find({"user_id": uid}).limit(50).to_list()
    bought = {i["product_id"]: i["unit_price_minor"] for o in orders for i in o["items"]}
    seen = await db.products.find({"_id": {"$in": [*saved, *bought]}}).to_list()
    prices = sorted(bought.values())
    return {
        "categories": Counter(p["category"] for p in seen),
        "brands": Counter(p["brand"] for p in seen),
        "bought": set(bought),
        "median_price": prices[len(prices) // 2] if prices else None,
        "has_history": bool(seen),
    }


async def recommend(db, uid: str, category: str | None, max_price: int | None, limit: int):
    prefs = await preferences(db, uid)
    query = ProductQuery(category=category, max_price=max_price, in_stock=True)
    products = await db.products.find(build_filter(query)).limit(300).to_list()
    scored = []
    for p in products:
        if p["_id"] not in prefs["bought"]:
            points, why = recommender.score(p, prefs, max_price * 100 if max_price else None)
            scored.append((points, p, why))
    scored.sort(key=lambda t: (-t[0], t[1]["price_minor"], t[1]["_id"]))
    items = [
        {"product": to_record(p), "score": pts, "reasons": why} for pts, p, why in scored[:limit]
    ]
    note = (
        None if prefs["has_history"] else "No history yet, so ranking uses rating and availability."
    )
    return items, note


async def vectors(db, ids: list[str], model: str) -> tuple[list[str], np.ndarray]:
    docs = await db.product_embeddings.find({"_id": {"$in": ids}, "model": model}).to_list()
    return [d["_id"] for d in docs], np.array([d["vector"] for d in docs], dtype=float)


async def products_in_order(db, ids: list[str]) -> list[dict]:
    found = {p["_id"]: p for p in await db.products.find({"_id": {"$in": ids}}).to_list()}
    return [found[i] for i in ids if i in found]


async def semantic(
    db, embedder: EmbeddingProvider | None, q: str, query: ProductQuery, limit: int, timeout: float
) -> dict:
    """Filters first, then similarity inside the filtered set. Falls back to keyword search."""
    keyword, _ = await catalog.search(db, query.model_copy(update={"q": q, "page_size": limit}))
    base = {
        "keyword_results": [to_record(p) for p in keyword],
        "results": [],
        "only_semantic": [],
        "mode": "keyword",
    }
    ids = [
        p["_id"]
        for p in await db.products.find(
            build_filter(query.model_copy(update={"q": None})), {"_id": 1}
        ).to_list()
    ]
    try:
        if embedder is None:
            raise EmbeddingError
        found, matrix = await vectors(db, ids, embedder.model)
        if not found:
            raise EmbeddingError
        query_vec = (
            await asyncio.wait_for(
                asyncio.to_thread(embedder.embed, [q], "RETRIEVAL_QUERY"), timeout
            )
        )[0]
    except (EmbeddingError, TimeoutError):
        return {**base, "note": "Smart search is unavailable, so keyword results are shown."}
    sims = matrix @ np.asarray(query_vec, dtype=float)
    top = np.argsort(-sims, kind="stable")[:limit]
    ordered = await products_in_order(db, [found[i] for i in top])
    sim_by_id = {found[i]: round(float(sims[i]), 3) for i in top}
    results = [{"product": to_record(p), "similarity": sim_by_id[p["_id"]]} for p in ordered]
    keyword_ids = {p["_id"] for p in keyword}
    return {
        **base,
        "mode": "semantic",
        "results": results,
        "note": None,
        "only_semantic": [
            r["product"]["id"] for r in results if r["product"]["id"] not in keyword_ids
        ],
    }


async def similar(db, product: dict, limit: int) -> tuple[list[dict], str]:
    """Nearest stored vectors in the same category; otherwise same category, closest price."""
    pool = await db.products.find(
        {"category": product["category"], "active": True, "_id": {"$ne": product["_id"]}}
    ).to_list()
    own = await db.product_embeddings.find_one({"_id": product["_id"]})
    ids, matrix = await vectors(db, [p["_id"] for p in pool], own["model"] if own else "")
    if own and ids:
        sims = matrix @ np.asarray(own["vector"], dtype=float)
        order = [ids[i] for i in np.argsort(-sims, kind="stable")[:limit]]
        return await products_in_order(db, order), "Semantically similar"
    pool.sort(key=lambda p: (abs(p["price_minor"] - product["price_minor"]), p["_id"]))
    return pool[:limit], "Same category, closest price"
