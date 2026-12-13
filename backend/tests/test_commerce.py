"""Needs a MongoDB replica set, because checkout uses transactions."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.v1.auth import attempts
from tests.test_catalog import api  # noqa: F401  (shared fixture)

A = "/api/v1"
KEYS = "demo-kestrel-keys"


def login(api: TestClient) -> str:  # noqa: F811
    attempts.clear()
    api.cookies.clear()
    email = f"{uuid4().hex[:8]}@example.com"
    body = {"email": email, "password": "correct-horse", "role": "admin"}
    assert api.post(f"{A}/auth/register", json=body).json()["role"] == "customer"
    return email


def buy(api: TestClient, qty: int, key: str):  # noqa: F811
    api.patch(f"{A}/cart/{KEYS}", json={"quantity": qty})
    return api.post(f"{A}/orders", headers={"Idempotency-Key": key})


def stock(api: TestClient) -> int:  # noqa: F811
    return api.get(f"{A}/products/{KEYS}").json()["stock_quantity"]


def test_login_required_and_admin_only(api: TestClient) -> None:  # noqa: F811
    api.cookies.clear()
    for path in ("cart", "orders", "wishlist", "admin/orders"):
        assert api.get(f"{A}/{path}").status_code == 401
    login(api)
    assert api.get(f"{A}/admin/orders").status_code == 403
    assert api.delete(f"{A}/admin/products/{KEYS}").status_code == 403


def test_total_stock_idempotency_and_ownership(api: TestClient) -> None:  # noqa: F811
    login(api)
    before = stock(api)
    order = buy(api, 2, "order-key-1").json()
    assert order["total_minor"] == 2 * 349900
    again = api.post(f"{A}/orders", headers={"Idempotency-Key": "order-key-1"}).json()
    assert again["_id"] == order["_id"] and stock(api) == before - 2
    login(api)
    assert api.get(f"{A}/orders/{order['_id']}").status_code == 404
    assert api.get(f"{A}/orders").json() == []


def test_bad_origin_and_password(api: TestClient) -> None:  # noqa: F811
    email = login(api)
    bad = {"email": email, "password": "wrong-password"}
    assert api.post(f"{A}/auth/login", json=bad).status_code == 401
    res = api.post(f"{A}/auth/logout", headers={"Origin": "https://evil.example"})
    assert res.status_code == 403


def test_admin_cancel_restocks_once(api: TestClient) -> None:  # noqa: F811
    login(api)
    before = stock(api)
    order = buy(api, 1, "order-key-2").json()
    email = login(api)
    db = api.app.state.db
    api.portal.call(db.users.update_one, {"_id": email}, {"$set": {"role": "admin"}})
    url = f"{A}/admin/orders/{order['_id']}"
    assert api.patch(url, json={"status": "cancelled"}).status_code == 200
    assert api.patch(url, json={"status": "cancelled"}).status_code == 409
    assert stock(api) == before
    new = {
        "name": "Demo Cable",
        "brand": "Lumo",
        "category": "accessories",
        "description": "Demo",
        "price_minor": 49900,
        "stock_quantity": 0,
    }
    created = api.post(f"{A}/admin/products", json=new)
    assert created.status_code == 201
    api.patch(f"{A}/cart/{KEYS}", json={"quantity": 1})
    path = f"{A}/cart/{created.json()['id']}"
    assert api.patch(path, json={"quantity": 1}).status_code == 409
