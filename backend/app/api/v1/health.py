from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from app.core import database

router = APIRouter(prefix="/health", tags=["health"])


class Health(BaseModel):
    status: Literal["ok", "unavailable"]


@router.get("/live")
async def live() -> Health:
    return Health(status="ok")


@router.get("/ready", responses={503: {"model": Health}})
async def ready(request: Request, response: Response) -> Health:
    if await database.ping(request.app.state.mongo):
        return Health(status="ok")
    response.status_code = 503
    return Health(status="unavailable")
