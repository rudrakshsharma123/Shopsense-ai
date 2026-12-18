import pytest
from pydantic import ValidationError

from app.ai.llm_client import LLMError
from app.api.v1.assistant import calls, get_llm
from app.schemas.assistant import Explanation, Focus, Intent, Plan, ReviewThemes
from tests.test_catalog import api  # noqa: F401
from tests.test_commerce import login

URL = "/api/v1/ai/chat"


class Fake:
    def __init__(self, intent=None, picks=(), plan=None, themes=None, focus=None):
        self.intent, self.picks, self.plan = intent, list(picks), plan
        self.themes, self.focus, self.seen = themes or [], focus or [], []

    async def generate(self, system, content, schema):
        self.seen.append((schema, content))
        if self.intent is None and self.plan is None:
            raise LLMError
        if schema is Plan:
            default = {"calls": [{"tool": "search_products", "intent": self.intent}]}
            return Plan.model_validate(self.plan or default)
        if schema is Explanation:
            return Explanation.model_validate({"picks": self.picks})
        if schema is ReviewThemes:
            return ReviewThemes.model_validate({"themes": self.themes})
        return Focus.model_validate({"specs": self.focus})


def ask(api, fake, **body):  # noqa: F811
    calls.clear()
    api.app.dependency_overrides[get_llm] = lambda: fake
    return api.post(URL, json={"message": "help me", **body})


def plan(*items):
    return Fake(plan={"calls": list(items)})


def review_plan(product):
    return plan({"tool": "get_product_reviews", "product": product})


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


def test_tool_argument_limits():
    for count in (1, 5):
        call = {"tool": "compare_products", "products": ["a"] * count}
        with pytest.raises(ValidationError):
            Plan.model_validate({"calls": [call]})
    with pytest.raises(ValidationError):
        Plan.model_validate({"calls": [{"tool": "run_sql", "query": "x"}]})


def test_invalid_ids_and_names(api):  # noqa: F811
    login(api)
    body = ask(api, plan({"tool": "get_product_details", "product": "nope-123"})).json()
    assert body["recommendations"] == [] and "couldn't find" in body["reply"]
    both = {"tool": "compare_products", "products": ["demo-lumo-air-13", "ghost"]}
    body = ask(api, plan(both)).json()
    assert body["comparison"] is None and "can't compare" in body["reply"]
    assert api.post("/api/v1/ai/compare", json={"products": ["x", "y"]}).status_code == 404


def test_comparison_states_missing_specs(api):  # noqa: F811
    login(api)
    names = ["Novira Slate 14", "demo-lumo-air-13"]
    fake = plan({"tool": "compare_products", "products": names})
    fake.focus = ["weight_kg"]
    comparison = ask(api, fake).json()["comparison"]
    row = next(r for r in comparison["rows"] if r["spec"] == "weight_kg")
    assert row["values"] == [1.4, None] and row["differs"]
    assert "Lumo Air 13 not specified" in comparison["notes"][0]


def test_tool_call_cap(api):  # noqa: F811
    login(api)
    call = {"tool": "get_product_details", "product": "demo-lumo-air-13"}
    assert len(ask(api, plan(*[call] * 5)).json()["recommendations"]) == 3


def test_review_summary_is_grounded(api):  # noqa: F811
    login(api)
    real = "rev-demo-novira-slate-14-2"
    themes = [
        {"label": "Fan noise", "sentiment": "complaint", "review_ids": [real, "fake-1"]},
        {"label": "Invented", "sentiment": "positive", "review_ids": ["fake-2"]},
    ]
    fake = review_plan("demo-novira-slate-14")
    fake.themes = themes
    summary = ask(api, fake).json()["reviews"]
    assert [t["review_ids"] for t in summary["themes"]] == [[real]]
    assert summary["count"] == 4 and summary["average"] == 3.5


@pytest.mark.parametrize(
    ("product", "words"), [("demo-orbit-one", "too few"), ("demo-lumo-air-13", "no reviews")]
)
def test_few_or_no_reviews_skip_the_model(api, product, words):  # noqa: F811
    login(api)
    fake = review_plan(product)
    body = ask(api, fake).json()
    assert words in body["reviews"]["note"] and body["reviews"]["themes"] == []
    assert ReviewThemes not in [schema for schema, _ in fake.seen]


def test_follow_up_receives_shown_products(api):  # noqa: F811
    login(api)
    first = ask(api, Fake({"category": "laptops"})).json()
    second = Fake({})
    ask(api, second, conversation_id=first["conversation_id"])
    assert "demo-novira-slate-14" in second.seen[0][1]


def test_similar_tool_excludes_the_product_itself(api):  # noqa: F811
    login(api)
    body = ask(api, plan({"tool": "get_similar_products", "product": "demo-sonara-hush"})).json()
    ids = [r["product"]["id"] for r in body["recommendations"]]
    assert ids and "demo-sonara-hush" not in ids
    assert (
        ask(api, plan({"tool": "get_similar_products", "product": "nope"})).json()[
            "recommendations"
        ]
        == []
    )
