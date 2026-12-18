"""Plain, testable matching and ranking. No model is involved and no score is invented."""

from typing import Any

from app.schemas.assistant import Intent, Requirement

Doc = dict[str, Any]
# use case -> (spec, +1 lower is better / -1 higher is better)
PREFERENCES = {
    "gaming": [("ram_gb", -1)],
    "travel": [("weight_kg", 1)],
    "battery": [("battery_hours", -1), ("battery_days", -1), ("battery_mah", -1)],
}


def check(product: Doc, need: Requirement) -> bool | None:
    """True or False when the stored spec answers the need, None when it is unknown."""
    actual = product["specifications"].get(need.spec)
    if actual is None:
        return None
    if need.op in ("min", "max"):
        numbers = (int, float)
        if not isinstance(actual, numbers) or not isinstance(need.value, numbers):
            return None
        return actual >= need.value if need.op == "min" else actual <= need.value
    same = str(actual).lower() == str(need.value).lower()
    return same if need.op == "is" else not same


def rank(products: list[Doc], intent: Intent) -> tuple[list[Doc], list[Doc]]:
    """Returns (ranked matches, products that only fail because a spec is unknown)."""
    matches, unverified = [], []
    for product in products:
        brand = product["brand"].lower()
        if brand in [b.lower() for b in intent.excluded_brands]:
            continue
        if intent.brands and brand not in [b.lower() for b in intent.brands]:
            continue
        results = [check(product, need) for need in intent.requirements]
        if False not in results:
            (unverified if None in results else matches).append(product)

    def key(product: Doc) -> tuple:
        specs = []
        for use in intent.use_cases:
            for name, direction in PREFERENCES[use]:
                value = product["specifications"].get(name)
                specs.append((value is None, direction * (value or 0)))
        sign = -1 if intent.sort_preference == "price_desc" else 1
        price = sign * product["price_minor"]
        first = (price,) if intent.sort_preference else ()
        return (product["stock_quantity"] == 0, *first, *specs, price, product["_id"])

    return sorted(matches, key=key), unverified


def score(p: Doc, prefs: dict, max_price_minor: int | None) -> tuple[int, list[str]]:
    """Fixed point rules. Every point is listed in the reasons, so the order is explainable."""
    points, why = 0, []

    def add(n: int, reason: str) -> None:
        nonlocal points
        points += n
        why.append(f"+{n} {reason}")

    if p["category"] in prefs["categories"]:
        add(2, f"you saved or bought {p['category']}")
    if p["brand"] in prefs["brands"]:
        add(1, f"a brand you chose before ({p['brand']})")
    median = prefs["median_price"]
    if max_price_minor is not None:
        add(2, "within your budget")
    elif median and 0.5 * median <= p["price_minor"] <= 1.5 * median:
        add(1, "close to what you usually spend")
    if p["rating"] is not None and p["rating"] >= 4:
        add(1, "rated 4 or higher")
    if p["stock_quantity"] > 0:
        add(1, "in stock")
    return points, why
