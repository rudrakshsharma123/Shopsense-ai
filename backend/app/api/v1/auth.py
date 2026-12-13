from collections import defaultdict
from time import monotonic

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

from app.api.v1.catalog import Db
from app.core import security

router = APIRouter(prefix="/auth", tags=["auth"])
attempts: dict[str, list[float]] = defaultdict(list)


class Credentials(BaseModel):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)


def limit(request: Request) -> None:
    """10 attempts a minute per client address; in memory, so per process."""
    key, now = request.client.host if request.client else "?", monotonic()
    attempts[key] = [t for t in attempts[key] if now - t < 60]
    if len(attempts[key]) >= 10:
        raise HTTPException(429, "Too many attempts. Wait a minute.")
    attempts[key].append(now)


async def sign_in(request: Request, response: Response, db: Db, user: dict) -> dict:
    secure = request.app.state.settings.app_env == "production"
    await security.start_session(db, response, user["_id"], secure)
    return {"email": user["_id"], "role": user["role"]}


@router.post("/register", status_code=201)
async def register(body: Credentials, request: Request, response: Response, db: Db) -> dict:
    limit(request)
    user = {
        "_id": body.email.lower(),
        "role": "customer",
        "password_hash": security.hasher.hash(body.password),
    }
    try:
        await db.users.insert_one(user)
    except DuplicateKeyError:
        raise HTTPException(409, "Could not register with that email") from None
    return await sign_in(request, response, db, user)


@router.post("/login")
async def login(body: Credentials, request: Request, response: Response, db: Db) -> dict:
    limit(request)
    user = await db.users.find_one({"_id": body.email.lower()})
    hashed = user["password_hash"] if user else security.DUMMY_HASH
    if not security.verify(hashed, body.password) or not user:
        raise HTTPException(401, "Email or password is incorrect")
    return await sign_in(request, response, db, user)


@router.post("/logout", status_code=204)
async def logout(request: Request, response: Response, db: Db) -> None:
    if token := request.cookies.get(security.COOKIE):
        await db.sessions.delete_one({"_id": security.digest(token)})
    response.delete_cookie(security.COOKIE)


@router.get("/me")
async def me(user: security.User) -> dict:
    return {"email": user["_id"], "role": user["role"]}
