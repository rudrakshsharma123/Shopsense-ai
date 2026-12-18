"""The only actions the model can request. Each validates input and reads only via the database."""

import json
import re
from typing import Any

from app.ai import prompts, recommender
from app.ai.llm_client import LLMError, LLMProvider
from app.repositories.catalog import build_filter, to_record
from app.schemas.assistant import Explanation, Focus, Intent, ReviewThemes
from app.schemas.catalog import ProductQuery

Doc = dict[str, Any]
MIN_REVIEWS = 3


def label(name: str) -> str:
    return name.replace("_", " ")


def show(name: str, value: object) -> str:
    value = "yes" if value is True else "no" if value is False else value
    return f"{label(name)}: {value}"


def card(p: Doc, reasons: list[str], tradeoffs: list[str]) -> Doc:
    return {"product": to_record(p), "reasons": reasons, "tradeoffs": tradeoffs}


async def resolve(db, ref: str) -> Doc | None:
    """A product id or exact name from the model; anything else is simply not found."""
    exact = {"$regex": f"^{re.escape(ref.strip())}$", "$options": "i"}
    return await db.products.find_one({"$or": [{"_id": ref}, {"name": exact}], "active": True})


async def search(db, llm: LLMProvider, intent: Intent, message: str) -> tuple[str, list[Doc]]:
    if not intent.category:
        return (
            "Which are you looking for: laptops, smartphones, headphones, "
            "smartwatches or accessories?"
        ), []
    low, high = intent.min_price, intent.max_price
    if low is not None and high is not None and low > high:
        low, high = high, low
    found = build_filter(ProductQuery(category=intent.category))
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
        return " ".join([text, *notes]), []
    facts = [{"id": p["_id"], "specifications": p["specifications"]} for p in shortlist]
    try:
        explained = await llm.generate(
            prompts.EXPLAIN, json.dumps({"shopper": message, "products": facts}), Explanation
        )
        picks = {p.product_id: p.highlights for p in explained.picks}
    except LLMError:
        picks = {}
    cheapest = min(p["price_minor"] for p in shortlist)
    results = []
    for p in shortlist:
        specs = p["specifications"]
        names = dict.fromkeys([r.spec for r in intent.requirements] + picks.get(p["_id"], []))
        reasons = [show(n, specs[n]) for n in names if specs.get(n) is not None]
        if high is not None:
            reasons.insert(0, "Within your budget")
        tradeoffs = [f"{label(n)} is not specified" for n, v in specs.items() if v is None]
        if p["stock_quantity"] == 0:
            tradeoffs.append("Currently out of stock")
        if p["price_minor"] > cheapest:
            tradeoffs.append("Costs more than another match")
        results.append(card(p, reasons, tradeoffs))
    count = "Here is 1 match." if len(results) == 1 else f"Here are {len(results)} matches."
    return " ".join([count, *notes]), results


def details(p: Doc) -> Doc:
    specs = p["specifications"]
    return card(
        p,
        [show(n, v) for n, v in specs.items() if v is not None],
        [f"{label(n)} is not specified" for n, v in specs.items() if v is None],
    )


async def compare(llm: LLMProvider, products: list[Doc], message: str) -> Doc:
    keys = list(dict.fromkeys(k for p in products for k in p["specifications"]))
    rows = []
    for key in keys:
        values = [p["specifications"].get(key) for p in products]
        known = {str(v) for v in values if v is not None}
        rows.append(
            {
                "spec": key,
                "values": values,
                "differs": len(known) > 1 or (None in values and bool(known)),
            }
        )
    differing = [r["spec"] for r in rows if r["differs"]]
    try:
        content = json.dumps({"shopper": message, "specs": differing})
        chosen = [
            s for s in (await llm.generate(prompts.FOCUS, content, Focus)).specs if s in differing
        ]
    except LLMError:
        chosen = []
    notes = []
    for spec in chosen or differing[:3]:
        row = next(r for r in rows if r["spec"] == spec)
        parts = [
            f"{p['name']} {'not specified' if v is None else show(spec, v).split(': ')[1]}"
            for p, v in zip(products, row["values"], strict=True)
        ]
        notes.append(f"{label(spec)}: " + " vs ".join(parts))
    return {"products": [to_record(p) for p in products], "rows": rows, "notes": notes}


async def review_summary(db, llm: LLMProvider, product: Doc) -> Doc:
    where = {"product_id": product["_id"]}
    docs = await db.reviews.find(where).sort("created_at", -1).limit(50).to_list()
    count = await db.reviews.count_documents(where)
    out = {
        "product": to_record(product),
        "count": count,
        "themes": [],
        "note": None,
        "average": round(sum(d["rating"] for d in docs) / len(docs), 1) if docs else None,
        "reviews": [{"id": d["_id"], "rating": d["rating"], "text": d["text"]} for d in docs],
    }
    if count == 0:
        out["note"] = "There are no reviews for this product yet."
    elif count < MIN_REVIEWS:
        out["note"] = f"Only {count} review(s) so far, which is too few to summarise."
    else:
        sent = [{"id": d["_id"], "rating": d["rating"], "text": d["text"][:300]} for d in docs]
        try:
            result = await llm.generate(prompts.THEMES, json.dumps(sent), ReviewThemes)
            valid = {d["_id"] for d in docs}
            for theme in result.themes:
                ids = [i for i in theme.review_ids if i in valid]  # drop invented ids
                if ids:
                    out["themes"].append({**theme.model_dump(), "review_ids": ids})
        except LLMError:
            out["note"] = "A summary is unavailable right now. Here are the reviews."
    return out
