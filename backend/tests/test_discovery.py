import pytest
from pymongo import MongoClient

from app.ai.embeddings import EmbeddingError, normalise, reindex
from app.api.v1.discovery import get_embedder
from tests.test_catalog import URI, api  # noqa: F401
from tests.test_commerce import login

A = "/api/v1"


class FakeEmbedder:
    model, fail = "fake", False

    def embed(self, texts, task):
        if self.fail:
            raise EmbeddingError
        out = []
        for text in map(str.lower, texts):
            quiet = "noise cancelling: yes" in text or "quiet" in text
            out.append(
                normalise(
                    [float(quiet), float("headphones" in text), float("laptops" in text), 0.1]
                )
            )
        return out


def sync_db(api):  # noqa: F811
    return MongoClient(URI)[api.app.state.settings.mongodb_db_name]


def prepare(api, indexed=True, fail=False):  # noqa: F811
    db, fake = sync_db(api), FakeEmbedder()
    db.product_embeddings.delete_many({})
    if indexed:
        reindex(db, fake)
    fake.fail = fail
    api.app.dependency_overrides[get_embedder] = lambda: fake
    login(api)
    return db, fake


def search(api, **params):  # noqa: F811
    return api.get(f"{A}/ai/semantic-search", params=params).json()


def test_reindex_only_embeds_what_changed(api):  # noqa: F811
    db, fake = prepare(api, indexed=False)
    assert reindex(db, fake) == 15 and reindex(db, fake) == 0
    db.products.update_one({"_id": "demo-orbit-one"}, {"$set": {"description": "Changed demo"}})
    assert reindex(db, fake) == 1


def test_semantic_finds_what_keyword_filters_miss(api):  # noqa: F811
    prepare(api)
    body = search(api, q="quiet commute")
    assert body["mode"] == "semantic" and body["keyword_results"] == []
    assert body["results"][0]["product"]["id"] == "demo-sonara-hush"
    assert "demo-sonara-hush" in body["only_semantic"]
    assert 0 < body["results"][0]["similarity"] <= 1


def test_semantic_respects_hard_filters(api):  # noqa: F811
    prepare(api)
    body = search(api, q="quiet commute", category="laptops", max_price=60000)
    assert body["results"] and all(
        r["product"]["category"] == "laptops" and r["product"]["price_minor"] <= 6_000_000
        for r in body["results"]
    )


@pytest.mark.parametrize(("indexed", "fail"), [(False, False), (True, True)])
def test_falls_back_to_keyword(api, indexed, fail):  # noqa: F811
    prepare(api, indexed=indexed, fail=fail)
    body = search(api, q="sonara")
    assert body["mode"] == "keyword" and body["note"] and body["results"] == []
    assert len(body["keyword_results"]) == 2


def test_similar_uses_vectors_then_falls_back(api):  # noqa: F811
    prepare(api)
    near = api.get(f"{A}/products/demo-sonara-hush/similar").json()
    assert near["basis"] == "Semantically similar"
    assert "demo-sonara-hush" not in [p["id"] for p in near["items"]]
    prepare(api, indexed=False)
    far = api.get(f"{A}/products/demo-sonara-hush/similar").json()
    assert far["basis"].startswith("Same category")
    assert api.get(f"{A}/products/nope/similar").status_code == 404


def test_recommendations_are_explainable_and_personal(api):  # noqa: F811
    prepare(api)
    cold = api.post(f"{A}/ai/recommendations", json={"limit": 12}).json()
    assert "No history" in cold["note"]
    assert api.put(f"{A}/wishlist/demo-sonara-buds").status_code == 204
    body = api.post(f"{A}/ai/recommendations", json={"limit": 12}).json()
    scores = [i["score"] for i in body["items"]]
    assert scores == sorted(scores, reverse=True) and body["note"] is None
    assert body["items"][0]["product"]["category"] == "headphones"
    assert "+2 you saved or bought headphones" in body["items"][0]["reasons"]
    assert all(i["product"]["stock_quantity"] > 0 for i in body["items"])
    cheap = api.post(f"{A}/ai/recommendations", json={"max_price": 3000}).json()
    assert cheap["items"] and all(i["product"]["price_minor"] <= 300000 for i in cheap["items"])
