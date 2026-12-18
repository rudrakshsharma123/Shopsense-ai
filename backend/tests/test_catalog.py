"""Needs a running MongoDB (TEST_MONGODB_URI, default localhost). Uses a throwaway database."""

import os
from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

from app.core.config import Settings
from app.main import create_app
from scripts.seed_products import seed

URI = os.getenv("TEST_MONGODB_URI", "mongodb://localhost:27017")


@pytest.fixture(scope="module")
def api() -> Iterator[TestClient]:
    name = f"shopsense_test_{uuid4().hex[:8]}"
    with MongoClient(URI, serverSelectionTimeoutMS=2000) as mongo:
        seed(mongo[name])
        settings = Settings(mongodb_uri=URI, mongodb_db_name=name, _env_file=None)
        with TestClient(create_app(settings)) as client:
            yield client
        mongo.drop_database(name)


def get(api: TestClient, **params: object) -> dict:
    return api.get("/api/v1/products", params=params).json()


def test_pages_do_not_overlap(api: TestClient) -> None:
    first, second = get(api, page_size=8), get(api, page_size=8, page=2)
    assert (first["total"], first["pages"], len(second["items"])) == (15, 2, 7)
    assert not {p["id"] for p in first["items"]} & {p["id"] for p in second["items"]}
    assert get(api, page=9)["items"] == []


def test_combined_filters(api: TestClient) -> None:
    items = get(api, category="laptops", max_price=60000, in_stock=True)["items"]
    assert [p["name"] for p in items] == ["Novira Slate 14"]


def test_search_brand_and_sort(api: TestClient) -> None:
    assert get(api, q="sonara")["total"] == 2
    assert get(api, q=".*")["total"] == 0
    prices = [p["price_minor"] for p in get(api, brand="Lumo", sort="price_asc")["items"]]
    assert prices == sorted(prices) and len(prices) == 4


@pytest.mark.parametrize("query", ["page=0", "page_size=500", "sort=x", "min_price=9&max_price=1"])
def test_rejects_bad_query(api: TestClient, query: str) -> None:
    assert api.get(f"/api/v1/products?{query}").status_code == 422


def test_detail(api: TestClient) -> None:
    body = api.get("/api/v1/products/demo-lumo-air-13").json()
    assert body["specifications"]["weight_kg"] is None and body["is_demo"]
    assert api.get("/api/v1/products/nope").status_code == 404


def test_reviews_endpoint(api: TestClient) -> None:
    body = api.get("/api/v1/products/demo-sonara-hush/reviews").json()
    assert body["count"] == 4 and 3.7 <= body["average"] <= 3.8
    assert all(r["is_demo"] for r in body["items"])
    empty = api.get("/api/v1/products/demo-lumo-air-13/reviews").json()
    assert empty["count"] == 0 and empty["average"] is None
    assert api.get("/api/v1/products/nope/reviews").status_code == 404
