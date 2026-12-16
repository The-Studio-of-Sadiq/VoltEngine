#!/usr/bin/env python3
import json
import re
from pathlib import Path

CATALOG_DIR = Path(r"C:\Users\rashe\Documents\voltengine\standards\packs\pack-iec-global\catalog")
cables = json.loads((CATALOG_DIR / "cables.json").read_text(encoding="utf-8"))

# Fix size_mm2 to be numeric
for c in cables:
    sz = c.get("size_mm2")
    if not isinstance(sz, (int, float)):
        m = re.search(r"(\d+)", str(sz))
        if m:
            c["size_mm2"] = int(m.group(1))
            print(f"Fixed: {c['id']} size={c['size_mm2']}")

(CATALOG_DIR / "cables.json").write_text(json.dumps(cables, indent=2, ensure_ascii=False), encoding="utf-8")
print("Fixed cable sizes")