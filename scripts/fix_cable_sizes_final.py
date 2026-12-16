#!/usr/bin/env python3
import json
import re
from pathlib import Path

CATALOG_DIR = Path(r"C:\Users\rashe\Documents\voltengine\standards\packs\pack-iec-global\catalog")
cables = json.loads((CATALOG_DIR / "cables.json").read_text(encoding="utf-8"))

for c in cables:
    cid = c.get("id", "")
    size = 0
    
    # Try to find "3xNNN" or "1xNNN" or "4xNNN" pattern first (phase conductor)
    m = re.search(r"(?:3x|1x|4x)(\d+)", cid)
    if m:
        size = int(m.group(1))
    else:
        # Fallback: last reasonable number
        numbers = re.findall(r"\d+", cid)
        for n in reversed(numbers):
            val = int(n)
            if 1.5 <= val <= 1000:
                size = val
                break
    
    c["size_mm2"] = size
    print(f"Fixed: {c['id']} size={size}")

(CATALOG_DIR / "cables.json").write_text(json.dumps(cables, indent=2, ensure_ascii=False), encoding="utf-8")
print("Fixed cable sizes properly")