import logging
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.api.v1 import admin, assistant, auth, catalog, discovery, health, shop
from app.core.config import Settings, get_settings
from app.core.database import create_client


def create_app(settings: Settings | None = None) -> FastAPI:
    if settings is None:
        try:
            settings = get_settings()
        except ValidationError as exc:
            names = ", ".join(
                str(e["loc"][0]).upper() if e["loc"] else e["msg"] for e in exc.errors()
            )
            sys.exit(f"Configuration error. Set these in .env: {names}")
    logging.basicConfig(level=settings.log_level.upper())

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.mongo = create_client(settings.mongodb_uri)
        app.state.db = app.state.mongo[settings.mongodb_db_name]
        yield
        await app.state.mongo.close()

    prod = settings.app_env == "production"
    app = FastAPI(
        title="ShopSense AI",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None if prod else "/docs",
        redoc_url=None,
        openapi_url=None if prod else "/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Idempotency-Key"],
    )
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(catalog.router, prefix="/api/v1")
    app.state.settings = settings

    @app.middleware("http")
    async def check_origin(request: Request, call_next):
        """CSRF defence: state-changing requests must come from a trusted origin."""
        origin = request.headers.get("origin")
        own = f"{request.url.scheme}://{request.url.netloc}"
        trusted = [*settings.cors_origin_list, own]
        if request.method not in ("GET", "HEAD", "OPTIONS") and origin and origin not in trusted:
            return JSONResponse({"detail": "Untrusted origin"}, status_code=403)
        return await call_next(request)

    @app.middleware("http")
    async def secure_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception) -> JSONResponse:
        # Type and path only; the client never sees internals.
        logging.getLogger("app").error("Unhandled %s on %s", type(exc).__name__, request.url.path)
        return JSONResponse({"detail": "Something went wrong. Please try again."}, 500)

    for module in (auth, shop, admin, assistant, discovery):
        app.include_router(module.router, prefix="/api/v1")
    return app
