"""Password hashing and server-side sessions held in an httpOnly cookie."""

import secrets
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Annotated, Any

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Depends, HTTPException, Request, Response

from app.api.v1.catalog import Db

COOKIE, LIFETIME = "session", timedelta(days=7)
hasher = PasswordHasher()
DUMMY_HASH = hasher.hash("timing-equaliser")


def digest(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def verify(hashed: str, password: str) -> bool:
    try:
        return hasher.verify(hashed, password)
    except VerificationError:
        return False


async def start_session(db: Db, response: Response, user_id: str, secure: bool) -> None:
    token = secrets.token_urlsafe(32)
    await db.sessions.insert_one(
        {"_id": digest(token), "user_id": user_id, "expires_at": datetime.now(UTC) + LIFETIME}
    )
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(LIFETIME.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=secure,
    )


async def current_user(request: Request, db: Db) -> dict[str, Any]:
    token = request.cookies.get(COOKIE)
    session = token and await db.sessions.find_one(
        {"_id": digest(token), "expires_at": {"$gt": datetime.now(UTC)}}
    )
    user = session and await db.users.find_one({"_id": session["user_id"]})
    if not user:
        raise HTTPException(401, "Please log in")
    return user


User = Annotated[dict[str, Any], Depends(current_user)]


async def admin_user(user: User) -> dict[str, Any]:
    if user["role"] != "admin":
        raise HTTPException(403, "Admin access required")
    return user
