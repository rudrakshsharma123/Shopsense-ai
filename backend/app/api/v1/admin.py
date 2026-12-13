from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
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
