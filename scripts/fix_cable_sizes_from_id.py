#!/usr/bin/env python3
import json
import re
from pathlib import Path

CATALOG_DIR = Path(r"C:\Users\rashe\Documents\voltengine\standards\packs\pack-iec-global\catalog")
cables = json.loads((CATALOG_DIR / "cables.json").read_text(encoding="utf-8"))

# Fix size_mm2 by extracting from ID
for c in cables:
    cid = c.get("id", "")
    # ID pattern: ...-3x400-185 or ...-25 or ...-3x50
    m = re.search(r"(?:3x|1x|4x)(\d+)(?:\+|-|$)", cid)
    if m:
        c["size_mm2"] = int(m.group(1))
    else:
        m = re.search(r"-(\d+)(?:\+|-|$)", cid)
        if m:
            c["size_mm2"] = int(m.group(1))
        else:
            c["size_mm2"] = 0
    print(f"Fixed: {c['id']} size={c['size_mm2']}")

(CATALOG_DIR / "cables.json").write_text(json.dumps(cables, indent=2, ensure_ascii=False), encoding="utf-8")
print("Fixed cable sizes from ID")