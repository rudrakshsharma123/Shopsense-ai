import pytest
from fastapi.testclient import TestClient

from app.core import database
from app.core.config import Settings
from app.main import create_app

SETTINGS = Settings(mongodb_uri="mongodb://localhost:1", mongodb_db_name="test", _env_file=None)


def test_live() -> None:
    with TestClient(create_app(SETTINGS)) as client:
        assert client.get("/api/v1/health/live").json() == {"status": "ok"}


@pytest.mark.parametrize(("up", "code"), [(True, 200), (False, 503)])
def test_ready(monkeypatch: pytest.MonkeyPatch, up: bool, code: int) -> None:
    async def fake_ping(_: object) -> bool:
        return up

    monkeypatch.setattr(database, "ping", fake_ping)
    with TestClient(create_app(SETTINGS)) as client:
        assert client.get("/api/v1/health/ready").status_code == code


def test_cors_rejects_unknown_origin() -> None:
    with TestClient(create_app(SETTINGS)) as client:
        res = client.get("/api/v1/health/live", headers={"Origin": "https://evil.example"})
        assert "access-control-allow-origin" not in res.headers
