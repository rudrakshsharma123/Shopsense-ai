from math import ceil

from pymongo.asynchronous.database import AsyncDatabase

from app.repositories import catalog
from app.schemas.catalog import ProductPage, ProductQuery


async def list_products(db: AsyncDatabase, query: ProductQuery) -> ProductPage:
    items, total = await catalog.search(db, query)
    return ProductPage(
        items=items, total=total, page=query.page, pages=ceil(total / query.page_size)
    )
