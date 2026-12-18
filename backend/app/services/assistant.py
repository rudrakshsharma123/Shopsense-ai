import json
from dataclasses import dataclass, field

from app.ai import prompts, tools
from app.ai.llm_client import LLMProvider
from app.schemas.assistant import (
    CompareCall,
    DetailsCall,
    Plan,
    ReviewsCall,
    SearchCall,
    SimilarCall,
)
from app.services import discovery

MAX_CALLS = 3  # one planning step, so the model can never loop


@dataclass
class Outcome:
    texts: list[str] = field(default_factory=list)
    intent: dict | None = None
    recommendations: list = field(default_factory=list)
    comparison: dict | None = None
    reviews: dict | None = None

    def shown(self) -> list[dict]:
        cards = [r["product"] for r in self.recommendations]
        cards += self.comparison["products"] if self.comparison else []
        cards += [self.reviews["product"]] if self.reviews else []
        return [{"id": p["id"], "name": p["name"]} for p in cards]


async def answer(db, llm: LLMProvider, message: str, history: list[str], state: dict) -> Outcome:
    """Raises LLMError if the plan cannot be obtained."""
    content = json.dumps(
        {
            "previous": state.get("intent", {}),
            "earlier": history[-6:],
            "shown": state.get("shown", []),
            "new": message,
        }
    )
    plan = await llm.generate(prompts.PLAN, content, Plan)
    out = Outcome()
    for call in plan.calls[:MAX_CALLS]:
        if isinstance(call, SearchCall):
            text, found = await tools.search(db, llm, call.intent, message)
            out.texts.append(text)
            out.recommendations += found
            out.intent = call.intent.model_dump()
        elif isinstance(call, DetailsCall):
            product = await tools.resolve(db, call.product)
            if product:
                out.recommendations.append(tools.details(product))
            else:
                out.texts.append(f"I couldn't find a product called “{call.product[:40]}”.")
        elif isinstance(call, SimilarCall):
            product = await tools.resolve(db, call.product)
            if product:
                found, how = await discovery.similar(db, product, 3)
                out.recommendations += [tools.card(p, [how], []) for p in found]
                out.texts.append(f"Products similar to {product['name']}.")
            else:
                out.texts.append(f"I couldn't find a product called “{call.product[:40]}”.")
        elif isinstance(call, CompareCall):
            found = [await tools.resolve(db, ref) for ref in call.products]
            unique = {p["_id"]: p for p in found if p}
            if len(unique) < len(set(call.products)) or len(unique) < 2:
                out.texts.append("I couldn't find all of those products, so I can't compare them.")
            else:
                out.comparison = await tools.compare(llm, list(unique.values()), message)
                out.texts.append(f"Comparing {len(unique)} products.")
        elif isinstance(call, ReviewsCall):
            product = await tools.resolve(db, call.product)
            if product:
                out.reviews = await tools.review_summary(db, llm, product)
                out.texts.append(f"Reviews for {product['name']}.")
            else:
                out.texts.append(f"I couldn't find a product called “{call.product[:40]}”.")
    if not out.texts:
        out.texts.append(
            "I can search products, compare them or summarise reviews. What do you need?"
        )
    return out
