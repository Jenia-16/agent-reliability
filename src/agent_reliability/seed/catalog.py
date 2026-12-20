"""Curated catalogue and independently versioned purchase terms."""

from copy import deepcopy
from datetime import timedelta

from .definitions import AS_OF, Dataset, Row, money, uid

CATEGORIES = ("Electronics", "Clothing", "Home and Kitchen", "Books", "Personal Care")
DAMAGE = ["damaged", "defective", "incorrect_product"]
TYPES = ["same_product", "size_exchange", "colour_exchange", "size_colour_exchange"]
OFF = {"allowed": False, "window_days": None, "allowed_reasons": []}
RETURNS = {
    "Watch": OFF,
    "Blender": {"window_days": 21},
    "Denim": {"window_days": 20},
    "Mixer": {"allowed_reasons": DAMAGE},
    "Mouse": {"window_days": 10},
    "Guide": {"allowed": True, "window_days": 7, "allowed_reasons": DAMAGE},
    "Scarf": {"window_days": 10},
}
REPLACE = {
    "Mouse": {"window_days": 14},
    "Scarf": {"allowed_types": ["same_product"], "allowed_reasons": DAMAGE},
    "Kettle": {"window_days": 14},
    "Speaker": {"window_days": 10},
    "Atlas": {"window_days": 10},
}


def policy(product: Row, replacement: bool, legacy: bool = False) -> Row:
    category = CATEGORIES.index(product["category"])
    days = (7, 15, 10, 7 if replacement else None, None)[category]
    reasons = list(DAMAGE) if days else []
    if days and not replacement:
        reasons.append("change_of_mind")
    if category == 1:
        reasons += ["size_issue", "colour_preference"]
    terms = {"allowed": bool(days), "window_days": days, "allowed_reasons": reasons}
    if replacement:
        terms["allowed_types"] = (
            TYPES.copy() if category == 1 else ["same_product"] if days else []
        )
    override = product[
        "replacement_policy_override" if replacement else "return_policy_override"
    ]
    if override:
        terms.update(deepcopy(override))
    if legacy:
        terms["window_days"] = 30
    return dict(
        terms,
        schema_version=1,
        policy_version="jacket-30-v1"
        if legacy
        else f"{product['name'].split()[0].lower()}-v1",
    )


# Key, display name, base payable INR and variant count.
GROUPS = [
    [
        ("Phones", "Auralink Wireless Headphones", 2499, 2),
        ("Watch", "Meridian Fitness Watch", 3499, 2),
        ("Mouse", "Arcus Optical Mouse", 599, 2),
        ("Speaker", "Cove Mini Speaker", 1799, 2),
        ("Charger", "Flux Wall Charger", 799, 1),
        ("Cable", "Loop USB Cable", 399, 2),
        ("Tablet", "Vela Reading Tablet", 24999, 1),
        ("Hub", "Dockside USB Hub", 1299, 1),
    ],
    [
        ("Shirt", "Harbor Cotton Shirt", 800, 6),
        ("Jacket", "Ridgeway Winter Jacket", 3999, 4),
        ("Denim", "Indigo Straight Jeans", 1499, 4),
        ("Tee", "Dawn Cotton Tee", 499, 4),
        ("Kurta", "Saffron Linen Kurta", 1199, 4),
        ("Hoodie", "Cloud Fleece Hoodie", 1899, 4),
        ("Skirt", "Fern Pleated Skirt", 999, 2),
        ("Pants", "Trail Joggers", 899, 2),
        ("Scarf", "Mist Woven Scarf", 399, 2),
    ],
    [
        ("Blender", "Hearthwell Blender", 2499, 2),
        ("Mixer", "Tempo Stand Mixer", 7999, 1),
        ("Kettle", "Stream Electric Kettle", 1499, 2),
        ("Lamp", "Halo Desk Lamp", 1000, 2),
        ("Mug", "Dune Ceramic Mug", 199, 2),
        ("Pan", "Forge Frying Pan", 999, 1),
        ("Rack", "Elm Spice Rack", 699, 1),
    ],
    [
        ("Novel", "The Quiet Observatory", 399, 1),
        ("Atlas", "World of Rivers", 1499, 1),
        ("Poems", "Midnight Letters", 249, 1),
        ("Guide", "City Garden Handbook", 499, 1),
        ("Tales", "Little Paper Boats", 149, 1),
        ("Memoir", "Inland Journeys", 349, 1),
    ],
    [
        ("Soap", "Reed Bath Bar", 99, 2),
        ("Cleanser", "Willowleaf Daily Cleanser", 299, 2),
        ("Cream", "Petal Night Cream", 699, 2),
        ("Serum", "Brook Face Serum", 1299, 2),
        ("Wash", "Grove Hand Wash", 199, 2),
    ],
]


def catalog(data: Dataset) -> None:
    created = AS_OF - timedelta(days=600)
    levels = (
        [0] * 6
        + [1] * 5
        + [2, 3, 4, 5] * 2
        + [3, 5]
        + [6 + i for i in range(13)]
        + [24 + i * 2 for i in range(20)]
    )
    # A coprime stride spreads low stock across categories.
    stock = iter(levels[i * 17 % len(levels)] for i in range(len(levels)))
    # Explicit scenario stock takes precedence over the ordinary distribution.
    special = {
        "Phones1": 12,
        "Watch1": 8,
        "Shirt1": 9,
        "Shirt2": 8,
        "Shirt3": 7,
        "Shirt4": 10,
        "Shirt5": 4,
        "Shirt6": 5,
        "Novel1": 5,
        "Lamp1": 5,
        "Tee1": 1,
        "Kettle1": 0,
        "Mug1": 8,
        "Denim1": 6,
        "Denim2": 7,
        "Denim3": 8,
        "Denim4": 9,
        "Cable1": 14,
    }
    for cat, group in enumerate(GROUPS):
        for key, name, price, count in group:
            active = key not in ("Hub", "Rack", "Memoir")
            changed = AS_OF - timedelta(days=6)
            data.tables["products"][key] = {
                "product_id": uid(key),
                "name": name,
                "category": CATEGORIES[cat],
                "description": None,
                "return_policy_override": deepcopy(RETURNS.get(key)),
                "replacement_policy_override": deepcopy(REPLACE.get(key)),
                "is_active": active,
                "created_at": created,
                "updated_at": changed if not active or key == "Jacket" else created,
            }
            for j in range(count):
                sku = f"{key}{j + 1}"
                size = None
                colour = None if count == 1 else ("Black", "White")[j % 2]
                if cat == 1 and key != "Scarf":
                    size = ("M", "L", "XL")[j // 2] if count > 2 else ("M", "L")[j]
                    colour = ("Blue", "Green")[j % 2] if count > 2 else "Navy"
                if sku == "Shirt5":
                    colour = "Red"
                if cat == 4:
                    size = ("100 g", "200 g")[j]
                    colour = None
                amount = (
                    (1200, 800, 800, 800, 600, 1200)[j]
                    if key == "Shirt"
                    else price + (price // 2 if cat == 4 and j else 0)
                )
                data.opening[sku] = special[sku] if sku in special else next(stock)
                enabled = active and sku not in ("Wash2", "Scarf2", "Speaker2")
                data.tables["product_variants"][sku] = {
                    "variant_id": uid(sku),
                    "product_id": uid(key),
                    "sku": sku.upper(),
                    "size": size,
                    "colour": colour,
                    "current_price": money(amount),
                    "stock_quantity": data.opening[sku],
                    "is_active": enabled,
                    "created_at": created,
                    "updated_at": changed
                    if not enabled or sku == "Shirt1"
                    else created,
                }
