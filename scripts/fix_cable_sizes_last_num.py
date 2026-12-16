#!/usr/bin/env python3
import json
import re
from pathlib import Path

CATALOG_DIR = Path(r"C:\Users\rashe\Documents\voltengine\standards\packs\pack-iec-global\catalog")
cables = json.loads((CATALOG_DIR / "cables.json").read_text(encoding="utf-8"))

# Fix size_mm2 by extracting the LAST number in the ID (the size)
for c in cables:
    cid = c.get("id", "")
    # Find all numbers in the ID, take the last one that's a reasonable cable size (>= 1.5)
    numbers = re.findall(r"\d+", cid)
    size = 0
    for n in reversed(numbers):
        val = int(n)
        if 1.5 <= val <= 1000:  # reasonable cable size range
            size = val
            break
    c["size_mm2"] = size
    print(f"Fixed: {c['id']} size={size}")

(CATALOG_DIR / "cables.json").write_text(json.dumps(cables, indent=2, ensure_ascii=False), encoding="utf-8")
print("Fixed cable sizes from ID (last number)")