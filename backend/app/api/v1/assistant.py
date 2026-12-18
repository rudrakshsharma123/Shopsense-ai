from collections import defaultdict
from datetime import UTC, datetime
from time import monotonic
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request

from app.ai import tools
from app.ai.llm_client import GeminiProvider, LLMError, LLMProvider
from app.api.v1.catalog import Db
from app.core.security import User
from app.schemas.assistant import (
    ChatReply,
    ChatRequest,
    CompareRequest,
    Comparison,
    ReviewsRequest,
    ReviewSummary,
)
from app.services.assistant import answer

router = APIRouter(prefix="/ai", tags=["assistant"])
calls: dict[str, list[float]] = defaultdict(list)


def throttle(request: Request, user: dict) -> float:
    uid, now = user["_id"], monotonic()
    calls[uid] = [t for t in calls[uid] if now - t < 60]
    if len(calls[uid]) >= request.app.state.settings.ai_rate_limit_per_minute:
        raise HTTPException(429, "Too many messages. Wait a minute.")
    calls[uid].append(now)
    return now


def get_llm(request: Request) -> LLMProvider:
    s = request.app.state.settings
    if not s.gemini_api_key:
        raise HTTPException(503, "The assistant is not configured. Use product search.")
    if not hasattr(request.app.state, "llm"):
        request.app.state.llm = GeminiProvider(
            s.gemini_api_key.get_secret_value(), s.gemini_model, s.llm_timeout_seconds
        )
    return request.app.state.llm


@router.post("/chat")
async def chat(
    body: ChatRequest,
    request: Request,
    user: User,
    db: Db,
    llm: Annotated[LLMProvider, Depends(get_llm)],
) -> ChatReply:
    uid = user["_id"]
    throttle(request, user)
    conversation = {}
    if body.conversation_id:
        conversation = await db.conversations.find_one(
            {"_id": body.conversation_id, "user_id": uid}
        )
        if not conversation:
            raise HTTPException(404, "Conversation not found")
    cid = body.conversation_id or uuid4().hex
    history = [m["text"] for m in conversation.get("messages", []) if m["role"] == "user"]
    try:
        out = await answer(db, llm, body.message, history, conversation)
    except LLMError:
        raise HTTPException(
            503, "The assistant could not respond. Try again or use product search."
        ) from None
    reply = ChatReply(
        conversation_id=cid,
        reply=" ".join(out.texts),
        recommendations=out.recommendations,
        comparison=out.comparison,
        reviews=out.reviews,
    )
    extras = reply.model_dump(exclude={"conversation_id", "reply"})
    turns = [
        {"role": "user", "text": body.message},
        {"role": "assistant", "text": reply.reply, **extras},
    ]
    keep = out.intent if out.intent is not None else conversation.get("intent", {})
    await db.conversations.update_one(
        {"_id": cid, "user_id": uid},
        {
            "$set": {
                "intent": keep,
                "shown": out.shown() or conversation.get("shown", []),
                "saved_at": datetime.now(UTC),
            },
            "$push": {"messages": {"$each": turns, "$slice": -40}},
        },
        upsert=True,
    )
    return reply


@router.post("/compare")
async def compare(
    body: CompareRequest,
    request: Request,
    user: User,
    db: Db,
    llm: Annotated[LLMProvider, Depends(get_llm)],
) -> Comparison:
    throttle(request, user)
    found = [await tools.resolve(db, ref) for ref in body.products]
    unique = {p["_id"]: p for p in found if p}
    if len(unique) < len(set(body.products)) or len(unique) < 2:
        raise HTTPException(404, "One or more products were not found")
    return Comparison.model_validate(await tools.compare(llm, list(unique.values()), ""))


@router.post("/reviews/summary")
async def reviews(
    body: ReviewsRequest,
    request: Request,
    user: User,
    db: Db,
    llm: Annotated[LLMProvider, Depends(get_llm)],
) -> ReviewSummary:
    throttle(request, user)
    product = await tools.resolve(db, body.product)
    if not product:
        raise HTTPException(404, "Product not found")
    return ReviewSummary.model_validate(await tools.review_summary(db, llm, product))


@router.get("/conversations/latest")
async def latest(user: User, db: Db) -> dict:
    """Saved cards are a snapshot; the product page always shows current price and stock."""
    found = await db.conversations.find_one({"user_id": user["_id"]}, sort=[("saved_at", -1)])
    if not found:
        return {"conversation_id": None, "messages": []}
    return {"conversation_id": found["_id"], "messages": found["messages"]}
