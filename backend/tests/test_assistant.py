import pytest
from pydantic import ValidationError

from app.ai.llm_client import LLMError
from app.api.v1.assistant import calls, get_llm
from app.schemas.assistant import Explanation, Intent
from tests.test_catalog import api  # noqa: F401
from tests.test_commerce import login

URL = "/api/v1/ai/chat"


class Fake:
    def __init__(self, intent=None, picks=()):
        self.intent, self.picks = intent, list(picks)

    async def generate(self, system, content, schema):
        if self.intent is None:
            raise LLMError
        if schema is Intent:
            return Intent.model_validate(self.intent)
        return Explanation.model_validate({"picks": self.picks})


def ask(api, fake, **body):  # noqa: F811
    calls.clear()
    api.app.dependency_overrides[get_llm] = lambda: fake
    return api.post(URL, json={"message": "help me", **body})


def test_only_retrieved_products_and_stored_facts(api):  # noqa: F811
    login(api)
    intent = {
        "category": "laptops",
        "max_price": 60000,
        "requirements": [{"spec": "ram_gb", "op": "min", "value": 16}],
    }
    fake = Fake(intent, [{"product_id": "invented-laptop", "highlights": ["ram_gb"]}])
    found = ask(api, fake).json()["recommendations"]
    assert [r["product"]["id"] for r in found] == ["demo-novira-slate-14"]
    assert "ram gb: 16" in found[0]["reasons"]


def test_missing_spec_is_not_a_match(api):  # noqa: F811
    login(api)
    need = [{"spec": "weight_kg", "op": "max", "value": 1.5}]
    body = ask(api, Fake({"category": "laptops", "requirements": need})).json()
    assert [r["product"]["name"] for r in body["recommendations"]] == ["Novira Slate 14"]
    assert "Lumo Air 13" in body["reply"]


def test_no_match_clarification_and_failure(api):  # noqa: F811
    login(api)
    none = ask(api, Fake({"category": "laptops", "max_price": 100})).json()
    assert none["recommendations"] == [] and "No product matches" in none["reply"]
    assert "Which are you looking for" in ask(api, Fake({})).json()["reply"]
    assert ask(api, Fake()).status_code == 503


def test_conversations_are_private(api):  # noqa: F811
    login(api)
    cid = ask(api, Fake({})).json()["conversation_id"]
    assert len(api.get("/api/v1/ai/conversations/latest").json()["messages"]) == 2
    login(api)
    assert ask(api, Fake({}), conversation_id=cid).status_code == 404


def test_intent_schema_rejects_bad_output():
    for bad in ({"category": "cars"}, {"max_price": -1}):
        with pytest.raises(ValidationError):
            Intent.model_validate(bad)
