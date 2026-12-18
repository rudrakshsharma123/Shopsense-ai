from fastapi.testclient import TestClient

from tests.test_catalog import api  # noqa: F401
from tests.test_commerce import KEYS, buy, login

A = "/api/v1/admin"


def promote(api: TestClient) -> None:  # noqa: F811
    email = login(api)
    db = api.app.state.db
    api.portal.call(db.users.update_one, {"_id": email}, {"$set": {"role": "admin"}})


def test_dashboard_endpoints_are_admin_only(api: TestClient) -> None:  # noqa: F811
    api.cookies.clear()
    assert api.get(f"{A}/stats").status_code == 401
    login(api)
    for path in ("stats", "products"):
        assert api.get(f"{A}/{path}").status_code == 403


def test_admin_stats_and_product_list(api: TestClient) -> None:  # noqa: F811
    login(api)
    assert buy(api, 1, "admin-order-1").status_code == 201
    promote(api)
    stats = api.get(f"{A}/stats").json()
    assert stats["orders"] >= 1 and stats["revenue_minor"] >= 349900
    assert stats["products_active"] == 15 and stats["out_of_stock"] == 2
    assert api.delete(f"{A}/products/{KEYS}").status_code == 204
    listing = api.get(f"{A}/products", params={"q": "kestrel"}).json()
    row = next(p for p in listing["items"] if p["id"] == KEYS)
    assert row["active"] is False and listing["total"] == 3
    assert api.get(f"/api/v1/products/{KEYS}").status_code == 404
    assert api.get(f"{A}/stats").json()["products_inactive"] == 1
