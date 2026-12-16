#!/usr/bin/env python3
import json
import re
from pathlib import Path

CATALOG_DIR = Path(r"C:\Users\rashe\Documents\voltengine\standards\packs\pack-iec-global\catalog")
cables = json.loads((CATALOG_DIR / "cables.json").read_text(encoding="utf-8"))

# Fix size_mm2 to be numeric - extract phase conductor size properly
for c in cables:
    sz = c.get("size_mm2")
    if not isinstance(sz, (int, float)):
        size_str = str(sz)
        # Try to match patterns like "3x25+16", "3x50", "25", etc.
        # Phase conductor is the number after "3x" or "1x" or just the first number
        m = re.search(r"(?:3x|1x|4x)(\d+)", size_str)
        if m:
            c["size_mm2"] = int(m.group(1))
        else:
            m = re.search(r"^(\d+)", size_str)
            if m:
                c["size_mm2"] = int(m.group(1))
            else:
                c["size_mm2"] = 0
        print(f"Fixed: {c['id']} size={c['size_mm2']} (was: {size_str})")

(CATALOG_DIR / "cables.json").write_text(json.dumps(cables, indent=2, ensure_ascii=False), encoding="utf-8")
print("Fixed cable sizes properly")