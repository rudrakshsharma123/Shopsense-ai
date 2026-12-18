from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from app.ai.embeddings import EmbeddingProvider, GeminiEmbedder
from app.api.v1.assistant import throttle
from app.api.v1.catalog import Db
from app.core.security import User
from app.repositories.catalog import to_record
from app.schemas.catalog import CategoryId, Product, ProductQuery
from app.services import discovery

router = APIRouter(tags=["discovery"])


def get_embedder(request: Request) -> EmbeddingProvider | None:
    s = request.app.state.settings
    if not s.gemini_api_key:
        return None
    if not hasattr(request.app.state, "embedder"):
        request.app.state.embedder = GeminiEmbedder(
            s.gemini_api_key.get_secret_value(), s.embedding_model, s.embedding_dim
        )
    return request.app.state.embedder


class Scored(BaseModel):
    product: Product
    score: int
    reasons: list[str]


class Recommendations(BaseModel):
    items: list[Scored]
    note: str | None


class RecommendRequest(BaseModel):
    category: CategoryId | None = None
    max_price: int | None = Field(None, ge=1, le=10_000_000)
    limit: int = Field(6, ge=1, le=12)


class Hit(BaseModel):
    product: Product
    similarity: float


class SemanticResult(BaseModel):
    mode: Literal["semantic", "keyword"]
    note: str | None
    results: list[Hit]
    keyword_results: list[Product]
    only_semantic: list[str]


class SemanticParams(BaseModel):
    q: str = Field(min_length=2, max_length=200)
    category: CategoryId | None = None
    min_price: int | None = Field(None, ge=0, le=10_000_000)
    max_price: int | None = Field(None, ge=0, le=10_000_000)
    in_stock: bool = False
    limit: int = Field(6, ge=1, le=12)


@router.post("/ai/recommendations")
async def recommendations(body: RecommendRequest, user: User, db: Db) -> Recommendations:
    items, note = await discovery.recommend(
        db, user["_id"], body.category, body.max_price, body.limit
    )
    return Recommendations(items=items, note=note)


@router.get("/ai/semantic-search")
async def semantic_search(
    params: Annotated[SemanticParams, Query()],
    request: Request,
    user: User,
    db: Db,
    embedder: Annotated[EmbeddingProvider | None, Depends(get_embedder)],
) -> SemanticResult:
    throttle(request, user)
    query = ProductQuery(
        category=params.category,
        min_price=params.min_price,
        max_price=params.max_price,
        in_stock=params.in_stock,
    )
    timeout = request.app.state.settings.llm_timeout_seconds
    data = await discovery.semantic(db, embedder, params.q, query, params.limit, timeout)
    return SemanticResult.model_validate(data)


@router.get("/products/{product_id}/similar")
async def similar(product_id: str, db: Db) -> dict:
    product = await db.products.find_one({"_id": product_id, "active": True})
    if not product:
        raise HTTPException(404, "Product not found")
    items, how = await discovery.similar(db, product, 4)
    return {"basis": how, "items": [Product.model_validate(to_record(p)) for p in items]}
