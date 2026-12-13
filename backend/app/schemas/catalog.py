from typing import Literal

from pydantic import BaseModel, Field, model_validator

CategoryId = Literal["laptops", "smartphones", "headphones", "smartwatches", "accessories"]
Sort = Literal["newest", "price_asc", "price_desc"]


class Category(BaseModel):
    id: CategoryId
    name: str


class Product(BaseModel):
    id: str
    name: str
    brand: str
    category: CategoryId
    description: str
    price_minor: int = Field(ge=0)  # paise, tax included
    currency: Literal["INR"] = "INR"
    stock_quantity: int = Field(ge=0)
    images: list[str] = []
    specifications: dict[str, str | int | float | bool | None] = {}
    tags: list[str] = []
    rating: float | None = Field(None, ge=0, le=5)
    is_demo: bool


class ProductPage(BaseModel):
    items: list[Product]
    total: int
    page: int
    pages: int


class ProductQuery(BaseModel):
    q: str | None = Field(None, max_length=80)
    category: CategoryId | None = None
    brand: str | None = Field(None, max_length=60)
    min_price: int | None = Field(None, ge=0, le=10_000_000)  # rupees
    max_price: int | None = Field(None, ge=0, le=10_000_000)  # rupees
    in_stock: bool = False
    sort: Sort = "newest"
    page: int = Field(1, ge=1, le=1000)
    page_size: int = Field(12, ge=1, le=48)

    @model_validator(mode="after")
    def price_range(self) -> "ProductQuery":
        if None not in (self.min_price, self.max_price) and self.min_price > self.max_price:
            raise ValueError("min_price cannot exceed max_price")
        return self
