"""Provider boundary. The model sees only the text passed here, never the database."""

import asyncio
import logging
from typing import Protocol, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)
logger = logging.getLogger(__name__)


def plain_schema(node):
    """Drops the OpenAPI-only 'discriminator' keyword that Gemini's schema parser may reject."""
    if isinstance(node, dict):
        return {k: plain_schema(v) for k, v in node.items() if k != "discriminator"}
    if isinstance(node, list):
        return [plain_schema(v) for v in node]
    return node


class LLMError(Exception):
    pass


class LLMProvider(Protocol):
    async def generate(self, system: str, content: str, schema: type[T]) -> T: ...


class GeminiProvider:
    def __init__(self, api_key: str, model: str, timeout: float) -> None:
        self.client = genai.Client(api_key=api_key)
        self.model, self.timeout = model, timeout

    async def generate(self, system: str, content: str, schema: type[T]) -> T:
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_json_schema=schema.model_json_schema(),
        )
        for attempt in (1, 2):
            try:
                response = await asyncio.wait_for(
                    self.client.aio.models.generate_content(
                        model=self.model, contents=content, config=config
                    ),
                    self.timeout,
                )
                return schema.model_validate_json(response.text or "")
            except Exception as exc:  # SDK, network, timeout and validation failures
                # Type and status only, so keys and message text stay out of logs.
                logger.warning(
                    "LLM attempt %d failed: %s %s",
                    attempt,
                    type(exc).__name__,
                    getattr(exc, "code", ""),
                )
        raise LLMError
