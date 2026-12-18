import re
from datetime import UTC, datetime
from math import ceil
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from app.api.v1.catalog import Db
from app.api.v1.shop import Page
from app.core.security import admin_user
from app.schemas.catalog import CategoryId
from app.services import orders

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin_user)])


class ProductIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=120)
    brand: str = Field(min_length=1, max_length=60)
    category: CategoryId
    description: str = Field(max_length=2000)
    price_minor: int = Field(gt=0, le=1_000_000_000)
    stock_quantity: int = Field(ge=0, le=100_000)
    specifications: dict[str, str | int | float | bool | None] = {}
    tags: list[str] = []


class ProductPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(None, min_length=2, max_length=120)
    description: str | None = Field(None, max_length=2000)
    price_minor: int | None = Field(None, gt=0, le=1_000_000_000)
    stock_quantity: int | None = Field(None, ge=0, le=100_000)
    active: bool | None = None


class Status(BaseModel):
    status: Literal["shipped", "delivered", "cancelled"]


@router.post("/products", status_code=201)
async def create_product(body: ProductIn, db: Db) -> dict:
    now = datetime.now(UTC)
    doc = {
        "_id": f"p-{uuid4().hex[:12]}",
        **body.model_dump(),
        "currency": "INR",
        "images": [],
        "rating": None,
        "is_demo": True,
        "active": True,
        "created_at": now,
        "updated_at": now,
    }
    await db.products.insert_one(doc)
    return {"id": doc["_id"]}


@router.patch("/products/{product_id}")
async def update_product(product_id: str, body: ProductPatch, db: Db) -> dict:
    changes = {**body.model_dump(exclude_none=True), "updated_at": datetime.now(UTC)}
    result = await db.products.update_one({"_id": product_id}, {"$set": changes})
    if not result.matched_count:
        raise HTTPException(404, "Product not found")
    return {"id": product_id}


@router.delete("/products/{product_id}", status_code=204)
async def deactivate_product(product_id: str, db: Db) -> None:
    """Deactivates rather than deletes, so old orders keep their history."""
    await update_product(product_id, ProductPatch(active=False), db)


@router.get("/orders")
async def all_orders(db: Db, page: Page = 1) -> list[dict]:
    found = db.orders.find().sort("created_at", -1)
    return await found.skip((page - 1) * 20).limit(20).to_list()


@router.patch("/orders/{order_id}")
async def update_order(order_id: str, body: Status, request: Request, db: Db) -> dict:
    return await orders.set_status(request.app.state.mongo, db, order_id, body.status)


@router.get("/products")
async def list_products(
    db: Db, page: Page = 1, q: Annotated[str | None, Query(max_length=80)] = None
):
    """Includes inactive products, which the public catalogue hides."""
    where = {"name": {"$regex": re.escape(q), "$options": "i"}} if q else {}
    total = await db.products.count_documents(where)
    found = db.products.find(where).sort("name", 1).skip((page - 1) * 20).limit(20)
    return {
        "items": [{**d, "id": d["_id"]} async for d in found],
        "total": total,
        "pages": max(1, ceil(total / 20)),
    }


@router.get("/stats")
async def stats(db: Db) -> dict:
    cursor = await db.orders.aggregate(
        [{"$group": {"_id": "$status", "orders": {"$sum": 1}, "revenue": {"$sum": "$total_minor"}}}]
    )
    by_status = {g["_id"]: g for g in await cursor.to_list()}
    return {
        "revenue_minor": sum(g["revenue"] for s, g in by_status.items() if s != "cancelled"),
        "orders": sum(g["orders"] for g in by_status.values()),
        "orders_by_status": {s: g["orders"] for s, g in by_status.items()},
        "products_active": await db.products.count_documents({"active": True}),
        "products_inactive": await db.products.count_documents({"active": False}),
        "low_stock": await db.products.count_documents(
            {"active": True, "stock_quantity": {"$gt": 0, "$lt": 10}}
        ),
        "out_of_stock": await db.products.count_documents({"active": True, "stock_quantity": 0}),
        "customers": await db.users.count_documents({"role": "customer"}),
        "ai_conversations": await db.conversations.count_documents({}),
    }
