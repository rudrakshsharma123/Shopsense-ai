from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.catalog import CategoryId, Product

Spec = Literal[
    "ram_gb",
    "storage_gb",
    "screen_in",
    "weight_kg",
    "battery_mah",
    "battery_hours",
    "battery_days",
    "type",
    "wireless",
    "noise_cancelling",
    "gps",
    "water_resistance",
    "connectivity",
]


class Requirement(BaseModel):
    spec: Spec
    op: Literal["min", "max", "is", "is_not"]
    value: bool | float | str


class Intent(BaseModel):
    category: CategoryId | None = None
    min_price: float | None = Field(None, ge=0, description="rupees")
    max_price: float | None = Field(None, ge=0, description="rupees")
    brands: list[str] = Field([], max_length=8)
    excluded_brands: list[str] = Field([], max_length=8)
    requirements: list[Requirement] = Field([], max_length=8)
    use_cases: list[Literal["gaming", "travel", "battery"]] = []
    sort_preference: Literal["price_asc", "price_desc"] | None = None
    unsupported: list[str] = Field(
        [], max_length=5, description="wishes that no listed field can express"
    )


class Pick(BaseModel):
    product_id: str
    highlights: list[Spec] = Field(max_length=3)


class Explanation(BaseModel):
    picks: list[Pick] = Field(max_length=4)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    conversation_id: str | None = Field(None, max_length=40)


class Recommendation(BaseModel):
    product: Product
    reasons: list[str]
    tradeoffs: list[str]


class ChatReply(BaseModel):
    conversation_id: str
    reply: str
    recommendations: list[Recommendation] = []
