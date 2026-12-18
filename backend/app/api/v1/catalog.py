from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pymongo.asynchronous.database import AsyncDatabase

from app.repositories import catalog
from app.schemas.catalog import Category, Product, ProductPage, ProductQuery
from app.services.catalog import list_products

router = APIRouter(tags=["catalogue"])


def get_db(request: Request) -> AsyncDatabase:
    return request.app.state.db


Db = Annotated[AsyncDatabase, Depends(get_db)]


@router.get("/products")
async def products(db: Db, query: Annotated[ProductQuery, Query()]) -> ProductPage:
    return await list_products(db, query)


@router.get("/products/{product_id}")
async def product(db: Db, product_id: str) -> Product:
    found = await catalog.get(db, product_id)
    if not found:
        raise HTTPException(404, "Product not found")
    return Product.model_validate(found)


@router.get("/categories")
async def categories(db: Db) -> list[Category]:
    return [Category.model_validate(c) for c in await catalog.categories(db)]


@router.get("/brands")
async def brands(db: Db) -> list[str]:
    return await catalog.brands(db)


@router.get("/products/{product_id}/reviews")
async def product_reviews(db: Db, product_id: str) -> dict:
    """Stored reviews only; the AI summary is a separate endpoint."""
    if not await db.products.find_one({"_id": product_id, "active": True}, {"_id": 1}):
        raise HTTPException(404, "Product not found")
    docs = await db.reviews.find({"product_id": product_id}).sort("created_at", -1).to_list(50)
    average = round(sum(d["rating"] for d in docs) / len(docs), 1) if docs else None
    return {
        "count": len(docs),
        "average": average,
        "items": [
            {
                "id": d["_id"],
                "rating": d["rating"],
                "text": d["text"],
                "author": d["author"],
                "is_demo": d["is_demo"],
            }
            for d in docs
        ],
    }
