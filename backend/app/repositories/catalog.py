"""The only code that reads catalogue collections."""

import re
from typing import Any

from pymongo.asynchronous.database import AsyncDatabase

from app.schemas.catalog import ProductQuery

Doc = dict[str, Any]
SORTS = {
    "newest": ("created_at", -1),
    "price_asc": ("price_minor", 1),
    "price_desc": ("price_minor", -1),
}


def build_filter(query: ProductQuery) -> Doc:
    found: Doc = {"active": True}
    if query.category:
        found["category"] = query.category
    if query.brand:
        found["brand"] = query.brand
    price = {}
    if query.min_price is not None:
        price["$gte"] = query.min_price * 100
    if query.max_price is not None:
        price["$lte"] = query.max_price * 100
    if price:
        found["price_minor"] = price
    if query.in_stock:
        found["stock_quantity"] = {"$gt": 0}
    if query.q and query.q.strip():
        # Escaped, so user input is always matched as plain text.
        text = {"$regex": re.escape(query.q.strip()), "$options": "i"}
        found["$or"] = [{"name": text}, {"brand": text}, {"tags": text}]
    return found


def to_record(doc: Doc) -> Doc:
    return {**doc, "id": doc["_id"]}


async def search(db: AsyncDatabase, query: ProductQuery) -> tuple[list[Doc], int]:
    found = build_filter(query)
    field, direction = SORTS[query.sort]
    cursor = (
        db.products.find(found)
        .sort([(field, direction), ("_id", 1)])
        .skip((query.page - 1) * query.page_size)
        .limit(query.page_size)
    )
    return [to_record(d) async for d in cursor], await db.products.count_documents(found)


async def get(db: AsyncDatabase, product_id: str) -> Doc | None:
    doc = await db.products.find_one({"_id": product_id, "active": True})
    return to_record(doc) if doc else None


async def categories(db: AsyncDatabase) -> list[Doc]:
    return [to_record(d) async for d in db.categories.find().sort("name", 1)]


async def brands(db: AsyncDatabase) -> list[str]:
    return sorted(await db.products.distinct("brand", {"active": True}))
