import json

from app.ai import prompts, recommender
from app.ai.llm_client import LLMError, LLMProvider
from app.repositories.catalog import build_filter, to_record
from app.schemas.assistant import Explanation, Intent
from app.schemas.catalog import ProductQuery


def phrase(name: str, value: object) -> str:
    if isinstance(value, bool):
        value = "yes" if value else "no"
    return f"{name.replace('_', ' ')}: {value}"


async def answer(db, llm: LLMProvider, message: str, history: list[str], previous: dict) -> tuple:
    """Returns (intent, reply text, recommendations). Raises LLMError if extraction fails."""
    content = json.dumps({"previous": previous, "earlier": history[-6:], "new": message})
    intent = await llm.generate(prompts.EXTRACT, content, Intent)
    if not intent.category:
        return (
            intent,
            (
                "Which are you looking for: laptops, smartphones, headphones, "
                "smartwatches or accessories?"
            ),
            [],
        )
    low, high = intent.min_price, intent.max_price
    if low is not None and high is not None and low > high:
        low, high = high, low
    query = ProductQuery(category=intent.category)
    found = build_filter(query)
    price = {}
    if low is not None:
        price["$gte"] = round(low * 100)
    if high is not None:
        price["$lte"] = round(high * 100)
    if price:
        found["price_minor"] = price
    products = await db.products.find(found).limit(200).to_list()
    matches, unverified = recommender.rank(products, intent)
    shortlist = matches[:4]

    notes = []
    if intent.unsupported:
        notes.append(f"I can't check this from our data: {', '.join(intent.unsupported)[:200]}.")
    if unverified:
        names = ", ".join(p["name"] for p in unverified[:3])
        notes.append(f"Not confirmed because a specification is missing: {names}.")
    if not shortlist:
        text = "No product matches all of that. Try a higher budget or fewer requirements."
        return intent, " ".join([text, *notes]), []

    facts = [{"id": p["_id"], "specifications": p["specifications"]} for p in shortlist]
    try:
        explained = await llm.generate(
            prompts.EXPLAIN, json.dumps({"shopper": message, "products": facts}), Explanation
        )
        picks = {p.product_id: p.highlights for p in explained.picks}
    except LLMError:
        picks = {}  # the matches are still valid without the model's choice of highlights

    cheapest = min(p["price_minor"] for p in shortlist)
    results = []
    for p in shortlist:
        specs = p["specifications"]
        # Only ids in the shortlist are looked up, and only stored values are shown.
        names = dict.fromkeys([r.spec for r in intent.requirements] + picks.get(p["_id"], []))
        reasons = [phrase(n, specs[n]) for n in names if specs.get(n) is not None]
        if high is not None:
            reasons.insert(0, "Within your budget")
        tradeoffs = [
            f"{n.replace('_', ' ')} is not specified" for n, v in specs.items() if v is None
        ]
        if p["stock_quantity"] == 0:
            tradeoffs.append("Currently out of stock")
        if p["price_minor"] > cheapest:
            tradeoffs.append("Costs more than another match")
        results.append({"product": to_record(p), "reasons": reasons, "tradeoffs": tradeoffs})
    count = f"Here {'is 1 match' if len(results) == 1 else f'are {len(results)} matches'}."
    return intent, " ".join([count, *notes]), results
