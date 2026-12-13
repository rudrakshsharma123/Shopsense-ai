"""Usage: python -m scripts.make_admin you@example.com (register that account first)."""

import sys

from pymongo import MongoClient

from app.core.config import get_settings

settings = get_settings()
with MongoClient(settings.mongodb_uri) as client:
    result = client[settings.mongodb_db_name].users.update_one(
        {"_id": sys.argv[1].lower()}, {"$set": {"role": "admin"}}
    )
print("Now an admin" if result.matched_count else "No such account")
