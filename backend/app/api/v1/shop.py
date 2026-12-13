"""Cart, wishlist and orders. Every query is scoped to the logged-in user."""

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field

from app.api.v1.catalog import Db
from app.core.security import User
from app.services import orders

router = APIRouter(tags=["shop"])
Page = Annotated[int, Query(ge=1, le=1000)]


class Quantity(BaseModel):
    quantity: int = Field(ge=1, le=10)


async def require_product(db: Db, product_id: str) -> dict:
    product = await db.products.find_one({"_id": product_id, "active": True})
    if not product:
        raise HTTPException(404, "Product not found")
    return product


@router.get("/cart")
async def get_cart(user: User, db: Db) -> dict:
    cart = await db.carts.find_one({"_id": user["_id"]}) or {}
    items = []
    for product_id, qty in cart.get("items", {}).items():
        p = await db.products.find_one({"_id": product_id}) or {}
        items.append(
            {
                "product_id": product_id,
                "name": p.get("name", product_id),
                "quantity": qty,
                "unit_price_minor": p.get("price_minor", 0),
                "available": bool(p.get("active")) and p.get("stock_quantity", 0) >= qty,
            }
        )
    total = sum(i["quantity"] * i["unit_price_minor"] for i in items if i["available"])
    return {"items": items, "total_minor": total}


@router.patch("/cart/{product_id}")
async def set_item(product_id: str, body: Quantity, user: User, db: Db) -> dict:
    product = await require_product(db, product_id)
    if product["stock_quantity"] < body.quantity:
        raise HTTPException(409, "Not enough stock")
    await db.carts.update_one(
        {"_id": user["_id"]}, {"$set": {f"items.{product_id}": body.quantity}}, upsert=True
    )
    return await get_cart(user, db)


@router.delete("/cart/{product_id}")
async def remove_item(product_id: str, user: User, db: Db) -> dict:
    cart = await db.carts.find_one({"_id": user["_id"]}) or {}
    if product_id in cart.get("items", {}):
        await db.carts.update_one({"_id": user["_id"]}, {"$unset": {f"items.{product_id}": ""}})
    return await get_cart(user, db)


@router.get("/wishlist")
async def wishlist(user: User, db: Db) -> list[dict]:
    saved = await db.wishlists.find_one({"_id": user["_id"]}) or {}
    found = db.products.find({"_id": {"$in": saved.get("ids", [])}, "active": True})
    return [{"product_id": p["_id"], "name": p["name"]} async for p in found]


@router.put("/wishlist/{product_id}", status_code=204)
async def save(product_id: str, user: User, db: Db) -> None:
    await require_product(db, product_id)
    await db.wishlists.update_one(
        {"_id": user["_id"]}, {"$addToSet": {"ids": product_id}}, upsert=True
    )


@router.delete("/wishlist/{product_id}", status_code=204)
async def unsave(product_id: str, user: User, db: Db) -> None:
    await db.wishlists.update_one({"_id": user["_id"]}, {"$pull": {"ids": product_id}})


@router.post("/orders", status_code=201)
async def create_order(
    request: Request,
    user: User,
    db: Db,
    idempotency_key: Annotated[str, Header(min_length=8, max_length=80)],
) -> dict:
    return await orders.checkout(request.app.state.mongo, db, user["_id"], idempotency_key)


@router.get("/orders")
async def my_orders(user: User, db: Db, page: Page = 1) -> list[dict]:
    found = db.orders.find({"user_id": user["_id"]}).sort("created_at", -1)
    return await found.skip((page - 1) * 20).limit(20).to_list()


@router.get("/orders/{order_id}")
async def my_order(order_id: str, user: User, db: Db) -> dict:
    order = await db.orders.find_one({"_id": order_id, "user_id": user["_id"]})
    if not order:
        raise HTTPException(404, "Order not found")
    return order
