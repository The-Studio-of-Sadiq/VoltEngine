#!/usr/bin/env python3
"""
Add placeholder pricing for newly ingested F2/F3 catalog items
"""
import json
from pathlib import Path
from datetime import datetime

ROOT = Path(r"C:\Users\rashe\Documents\voltengine")
CATALOG_DIR = ROOT / "standards" / "packs" / "pack-iec-global" / "catalog"
RATES_DIR = ROOT / "standards" / "packs" / "pack-iec-global" / "rates"

# Load all catalog files
catalogs = {}
for f in CATALOG_DIR.glob("*.json"):
    data = json.loads(f.read_text(encoding="utf-8"))
    if isinstance(data, list):
        catalogs[f.stem] = data
    else:
        # Handle dict-based catalogs like relays_tcc
        catalogs[f.stem] = [data] if data else []

# Load rate cards
rate_cards = {}
for f in RATES_DIR.glob("*.json"):
    data = json.loads(f.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "items" in data:
        rate_cards[f.stem] = data
    else:
        # Skip list-based files like derating.json
        print(f"  Skipping {f.name} (not a rate card)")

print("Catalog items:")
for name, items in catalogs.items():
    print(f"  {name}: {len(items)} items")

# Collect all item IDs from catalogs
all_catalog_ids = set()
for name, items in catalogs.items():
    for item in items:
        if isinstance(item, dict) and item.get("id"):
            all_catalog_ids.add(item["id"])

print(f"\nTotal catalog IDs: {len(all_catalog_ids)}")

# Check which rate cards exist
for currency, card in rate_cards.items():
    items = card.get("items", {})
    missing = all_catalog_ids - set(items.keys())
    print(f"\n{currency}: {len(items)} priced, {len(missing)} missing")
    if missing:
        print(f"  Missing sample: {sorted(missing)[:10]}")

# Add placeholder prices for missing items
# Define base prices by type
BASE_PRICES = {
    "relay": {"material": 800, "install": 200},
    "breaker": {"material": 1200, "install": 300},
    "cable": {"material": 50, "install": 20},  # per meter
    "transformer": {"material": 5000, "install": 2000},
    "fuse": {"material": 100, "install": 50},
    "derating": {"material": 0, "install": 0},  # not priced
}

def get_base_price(item_type):
    return BASE_PRICES.get(item_type, {"material": 100, "install": 50})

# Update each rate card
for currency, card in rate_cards.items():
    items = card.get("items", {})
    added = 0
    for cat_id in all_catalog_ids:
        if cat_id in items:
            continue
        # Determine type from ID prefix
        item_type = "other"
        if cat_id.startswith("relay-"):
            item_type = "relay"
        elif cat_id.startswith("cb-"):
            item_type = "breaker"
        elif cat_id.startswith("cbl-"):
            item_type = "cable"
        elif cat_id.startswith("tx-"):
            item_type = "transformer"
        elif cat_id.startswith("fuse-"):
            item_type = "fuse"
        elif cat_id.startswith("derating-"):
            item_type = "derating"
        
        base = get_base_price(item_type)
        items[cat_id] = {
            "unit": "each" if item_type != "cable" else "meter",
            "material_cost": base["material"],
            "installation_cost": base["install"],
            "source_note": "Auto-generated placeholder; replace with current local supplier quotation."
        }
        added += 1
    print(f"  {currency}: added {added} placeholder prices")

    # Save updated rate card
    card["items"] = items
    card["effective_date"] = datetime.now().strftime("%Y-%m-%d")
    (RATES_DIR / f"{currency}.json").write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")

print("\nDone! Rate cards updated.")