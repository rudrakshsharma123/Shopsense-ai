from typing import Annotated, Literal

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


class Focus(BaseModel):
    specs: list[Spec] = Field(max_length=3)


class Theme(BaseModel):
    label: str = Field(min_length=2, max_length=40)
    sentiment: Literal["positive", "complaint"]
    review_ids: list[str] = Field(min_length=1)


class ReviewThemes(BaseModel):
    themes: list[Theme] = Field(max_length=6)


Ref = Annotated[str, Field(min_length=1, max_length=80)]


class SearchCall(BaseModel):
    tool: Literal["search_products"]
    intent: Intent


class DetailsCall(BaseModel):
    tool: Literal["get_product_details"]
    product: Ref


class CompareCall(BaseModel):
    tool: Literal["compare_products"]
    products: list[Ref] = Field(min_length=2, max_length=4)


class ReviewsCall(BaseModel):
    tool: Literal["get_product_reviews"]
    product: Ref


class SimilarCall(BaseModel):
    tool: Literal["get_similar_products"]
    product: Ref


class Plan(BaseModel):
    calls: list[
        Annotated[
            SearchCall | DetailsCall | CompareCall | ReviewsCall | SimilarCall,
            Field(discriminator="tool"),
        ]
    ]


class Row(BaseModel):
    spec: str
    values: list[str | int | float | bool | None]
    differs: bool


class Comparison(BaseModel):
    products: list[Product]
    rows: list[Row]
    notes: list[str]


class ReviewOut(BaseModel):
    id: str
    rating: int
    text: str


class ThemeOut(Theme):
    pass


class ReviewSummary(BaseModel):
    product: Product
    count: int
    average: float | None
    themes: list[ThemeOut]
    reviews: list[ReviewOut]
    note: str | None = None


class CompareRequest(BaseModel):
    products: list[Ref] = Field(min_length=2, max_length=4)


class ReviewsRequest(BaseModel):
    product: Ref


class ChatReply(BaseModel):
    conversation_id: str
    reply: str
    recommendations: list[Recommendation] = []
    comparison: Comparison | None = None
    reviews: ReviewSummary | None = None
