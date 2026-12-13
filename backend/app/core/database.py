"""MongoDB client lifecycle and reachability check."""

import logging
from typing import Any

from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError

logger = logging.getLogger(__name__)


def create_client(uri: str) -> AsyncMongoClient[dict[str, Any]]:
    """Connects lazily, so the API can start while the database is down."""
    return AsyncMongoClient(uri, serverSelectionTimeoutMS=2000, tz_aware=True)


async def ping(client: AsyncMongoClient[dict[str, Any]]) -> bool:
    try:
        await client.admin.command("ping")
    except PyMongoError as exc:
        # Log the type only: driver messages can include connection details.
        logger.warning("MongoDB ping failed: %s", type(exc).__name__)
        return False
    return True
