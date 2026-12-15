from collections import defaultdict
from datetime import UTC, datetime
from time import monotonic
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request

from app.ai.llm_client import GeminiProvider, LLMError, LLMProvider
from app.api.v1.catalog import Db
from app.core.security import User
from app.schemas.assistant import ChatReply, ChatRequest
from app.services.assistant import answer

router = APIRouter(prefix="/ai", tags=["assistant"])
calls: dict[str, list[float]] = defaultdict(list)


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
    uid, now = user["_id"], monotonic()
    calls[uid] = [t for t in calls[uid] if now - t < 60]
    if len(calls[uid]) >= request.app.state.settings.ai_rate_limit_per_minute:
        raise HTTPException(429, "Too many messages. Wait a minute.")
    calls[uid].append(now)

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
        intent, text, found = await answer(
            db, llm, body.message, history, conversation.get("intent", {})
        )
    except LLMError:
        raise HTTPException(
            503, "The assistant could not respond. Try again or use product search."
        ) from None
    reply = ChatReply(conversation_id=cid, reply=text, recommendations=found)
    turns = [
        {"role": "user", "text": body.message},
        {
            "role": "assistant",
            "text": text,
            "recommendations": [r.model_dump() for r in reply.recommendations],
        },
    ]
    await db.conversations.update_one(
        {"_id": cid, "user_id": uid},
        {
            "$set": {"intent": intent.model_dump(), "saved_at": datetime.now(UTC)},
            "$push": {"messages": {"$each": turns, "$slice": -40}},
        },
        upsert=True,
    )
    return reply


@router.get("/conversations/latest")
async def latest(user: User, db: Db) -> dict:
    """Saved cards are a snapshot; the product page always shows current price and stock."""
    found = await db.conversations.find_one({"user_id": user["_id"]}, sort=[("saved_at", -1)])
    if not found:
        return {"conversation_id": None, "messages": []}
    return {"conversation_id": found["_id"], "messages": found["messages"]}
