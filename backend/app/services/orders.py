"""Checkout and cancellation. Prices and stock come only from the database."""

from datetime import UTC, datetime

from fastapi import HTTPException
from pymongo import ReturnDocument
from pymongo.errors import OperationFailure

from app.core.security import digest


async def in_transaction(client, work):
    try:
        async with client.start_session() as session:
            return await session.with_transaction(work)
    except OperationFailure as exc:
        if exc.code == 20:  # standalone server
            raise HTTPException(503, "Checkout needs a MongoDB replica set or Atlas") from None
        raise


async def checkout(client, db, user_id: str, key: str) -> dict:
    order_id = digest(f"{user_id}:{key}")[:24]

    async def work(s):
        if existing := await db.orders.find_one({"_id": order_id}, session=s):
            return existing  # a repeated request never charges twice
        cart = await db.carts.find_one({"_id": user_id}, session=s)
        if not cart or not cart.get("items"):
            raise HTTPException(400, "Your cart is empty")
        lines = []
        for product_id, qty in cart["items"].items():
            product = await db.products.find_one_and_update(
                {"_id": product_id, "active": True, "stock_quantity": {"$gte": qty}},
                {"$inc": {"stock_quantity": -qty}},
                return_document=ReturnDocument.AFTER,
                session=s,
            )
            if not product:
                raise HTTPException(409, f"Not enough stock for {product_id}")
            lines.append(
                {
                    "product_id": product_id,
                    "name": product["name"],
                    "quantity": qty,
                    "unit_price_minor": product["price_minor"],
                }
            )
        order = {
            "_id": order_id,
            "user_id": user_id,
            "items": lines,
            "status": "placed",
            "total_minor": sum(x["quantity"] * x["unit_price_minor"] for x in lines),
            "payment": "mock_paid",
            "created_at": datetime.now(UTC),
        }
        await db.orders.insert_one(order, session=s)
        await db.carts.delete_one({"_id": user_id}, session=s)
        return order

    return await in_transaction(client, work)


NEXT = {"shipped": "placed", "delivered": "shipped", "cancelled": "placed"}


async def set_status(client, db, order_id: str, status: str) -> dict:
    async def work(s):
        order = await db.orders.find_one_and_update(
            {"_id": order_id, "status": NEXT[status]},
            {"$set": {"status": status}},
            return_document=ReturnDocument.AFTER,
            session=s,
        )
        if not order:
            raise HTTPException(409, "Order not found or status change not allowed")
        if status == "cancelled":
            for line in order["items"]:
                await db.products.update_one(
                    {"_id": line["product_id"]},
                    {"$inc": {"stock_quantity": line["quantity"]}},
                    session=s,
                )
        return order

    return await in_transaction(client, work)
