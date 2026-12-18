import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app

BASE = {"mongodb_uri": "mongodb://localhost:1", "mongodb_db_name": "t", "_env_file": None}


def test_security_headers_and_no_store() -> None:
    with TestClient(create_app(Settings(**BASE))) as client:
        res = client.get("/api/v1/health/live")
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["cache-control"] == "no-store"


def test_production_rejects_insecure_origin_and_hides_docs() -> None:
    with pytest.raises(ValidationError):
        Settings(**BASE, app_env="production", cors_origins="http://shop.example")
    prod = Settings(**BASE, app_env="production", cors_origins="https://shop.example")
    with TestClient(create_app(prod)) as client:
        assert client.get("/docs").status_code == 404


def test_unexpected_error_is_generic() -> None:
    app = create_app(Settings(**BASE))

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret internal detail")

    with TestClient(app, raise_server_exceptions=False) as client:
        res = client.get("/boom")
    assert res.status_code == 500 and "secret" not in res.text
