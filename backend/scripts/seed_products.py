"""Loads DEMO catalogue data. Brands, prices and specs are fictional. Safe to re-run."""

from datetime import UTC, datetime, timedelta

from pymongo import MongoClient

from app.core.config import get_settings

# category: (spec names, [(brand, model, rupees, stock, spec values)]); None = unknown
CATALOG = {
    "laptops": (("ram_gb", "storage_gb", "screen_in", "weight_kg"), [
        ("Novira", "Slate 14", 54990, 12, (16, 512, 14, 1.4)),
        ("Kestrel", "Forge 16", 99990, 4, (32, 1024, 16, 2.3)),
        ("Lumo", "Air 13", 38990, 0, (8, 256, 13.3, None))]),
    "smartphones": (("ram_gb", "storage_gb", "screen_in", "battery_mah"), [
        ("Orbit", "One", 17999, 30, (6, 128, 6.5, 5000)),
        ("Novira", "Pulse 5G", 29999, 15, (8, 256, 6.7, 4800)),
        ("Lumo", "Max", 64999, 6, (12, 512, 6.8, None))]),
    "headphones": (("type", "wireless", "noise_cancelling", "battery_hours"), [
        ("Sonara", "Hush", 8999, 20, ("over-ear", True, True, 40)),
        ("Sonara", "Buds", 2499, 50, ("in-ear", True, False, 24)),
        ("Kestrel", "Studio", 5499, 8, ("over-ear", False, False, None))]),
    "smartwatches": (("gps", "battery_days", "water_resistance"), [
        ("Orbit", "Band", 3999, 25, (False, 10, "IP68")),
        ("Orbit", "Watch S", 14999, 9, (True, 5, "5 ATM")),
        ("Lumo", "Trek", 22999, 0, (True, 14, None))]),
    "accessories": (("type", "connectivity"), [
        ("Kestrel", "Keys", 3499, 18, ("keyboard", "Bluetooth")),
        ("Novira", "Glide", 1299, 40, ("mouse", "2.4 GHz")),
        ("Lumo", "Hub 7", 2999, 11, ("USB hub", "USB-C"))]),
}  # fmt: skip


REVIEWS = {
    "demo-novira-slate-14": [
        (5, "Fast and light for everyday work."),
        (4, "Great keyboard, battery is decent."),
        (2, "Fan gets noisy under load."),
        (3, "Screen is fine but not very bright."),
    ],
    "demo-sonara-hush": [
        (5, "Noise cancelling works well on my commute."),
        (4, "Comfortable for long sessions, battery lasts days."),
        (2, "Ear cups feel warm after an hour."),
        (4, "Sound is clear; the app is basic."),
    ],
    "demo-orbit-one": [(4, "Good battery for the price."), (3, "Camera is average.")],
}  # fictional demo reviews


def seed_reviews(db) -> None:
    for product_id, rows in REVIEWS.items():
        for n, (rating, text) in enumerate(rows):
            db.reviews.replace_one(
                {"_id": f"rev-{product_id}-{n}"},
                {
                    "product_id": product_id,
                    "rating": rating,
                    "text": text,
                    "author": "Demo reviewer",
                    "is_demo": True,
                    "created_at": datetime(2026, 2, 1, tzinfo=UTC) + timedelta(days=n),
                },
                upsert=True,
            )
        db.products.update_one(
            {"_id": product_id}, {"$set": {"rating": round(sum(r for r, _ in rows) / len(rows), 1)}}
        )


def seed(db) -> int:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    count = 0
    for category, (keys, rows) in CATALOG.items():
        db.categories.replace_one({"_id": category}, {"name": category.title()}, upsert=True)
        for brand, model, rupees, stock, values in rows:
            product_id = f"demo-{brand}-{model}".lower().replace(" ", "-")
            added = start + timedelta(days=count)
            db.products.update_one(
                {"_id": product_id},
                {
                    "$set": {
                        "name": f"{brand} {model}",
                        "brand": brand,
                        "category": category,
                        "description": f"Demo listing for a fictional {category} product.",
                        "price_minor": rupees * 100,
                        "currency": "INR",
                        "stock_quantity": stock,
                        "images": [],
                        "specifications": dict(zip(keys, values, strict=True)),
                        "tags": [category, "demo"],
                        "rating": None,
                        "is_demo": True,
                        "active": True,
                        "updated_at": added,
                    },
                    "$setOnInsert": {"created_at": added},
                },
                upsert=True,
            )
            count += 1
    seed_reviews(db)
    for keys in (["category", "price_minor"], ["brand"], ["price_minor"], ["created_at"]):
        db.products.create_index([(k, 1) for k in keys])
    db.reviews.create_index("product_id")
    db.sessions.create_index("expires_at", expireAfterSeconds=0)
    db.orders.create_index([("user_id", 1), ("created_at", -1)])
    return count


if __name__ == "__main__":
    settings = get_settings()
    with MongoClient(settings.mongodb_uri) as client:
        print(f"Seeded {seed(client[settings.mongodb_db_name])} demo products")
