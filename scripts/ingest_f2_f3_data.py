#!/usr/bin/env python3
"""
Ingest F2/F3 manufacturer catalog data from Excel into:
- standards/packs/pack-iec-global/catalog/{relays,breakers,cables,transformers,fuses}.json
- standards/packs/pack-iec-global/rates/{derating,k-factors}.json
- core/src/voltengine/validation/references/ (V2 ETAP examples, V4 SC duty, G1 LLM prompts)
"""
import json
import openpyxl
from pathlib import Path
from datetime import datetime
import re

ROOT = Path(r"C:\Users\rashe\Documents\voltengine")
EXCEL = ROOT / "datasheets" / "VoltEngine_Manufacturer_Catalog_F2_F3.xlsx"
CATALOG_DIR = ROOT / "standards" / "packs" / "pack-iec-global" / "catalog"
RATES_DIR = ROOT / "standards" / "packs" / "pack-iec-global" / "rates"
VALIDATION_DIR = ROOT / "core" / "src" / "voltengine" / "validation" / "references"

CATALOG_DIR.mkdir(parents=True, exist_ok=True)
RATES_DIR.mkdir(parents=True, exist_ok=True)
VALIDATION_DIR.mkdir(parents=True, exist_ok=True)

wb = openpyxl.load_workbook(EXCEL, data_only=True)

def clean_val(v):
    return v if v is not None else ""

def load_existing(path, default_factory=list):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default_factory()

def save_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')

print("=== RELAYS ===")
ws = wb["Relays_IEC_IEEE"]
relays = load_existing(CATALOG_DIR / "relays.json")
existing_keys = {(r.get("manufacturer"), r.get("model"), r.get("standard"), r.get("curve_name")) for r in relays if r.get("manufacturer")}

for row in ws.iter_rows(min_row=4, max_row=ws.max_row, values_only=True):
    if not row[0] or str(row[0]).startswith("Manufacturer"):
        continue
    mfr, model, std, curve, *rest = row
    key = (mfr, model, std, curve)
    if key in existing_keys:
        print(f"  SKIP existing: {key}")
        continue
    coeff_a, coeff_b, exponent, reset, pickup, tms_td, doc, source = rest[:8]
    relay = {
        "type": "relay",
        "id": f"relay-{slugify(mfr)}-{slugify(model)}-{slugify(std)}-{slugify(curve)}",
        "name": f"{mfr} {model} {std} {curve}",
        "manufacturer": clean_val(mfr),
        "model": clean_val(model),
        "standard": clean_val(std),
        "curve_name": clean_val(curve),
        "coeff_a": coeff_a,
        "coeff_b": coeff_b,
        "exponent": exponent,
        "reset_time_s": reset,
        "pickup_range": clean_val(pickup),
        "tms_td_range": clean_val(tms_td),
        "document_ref": clean_val(doc),
        "source_link": clean_val(source),
        "data_quality": "verified",
        "provenance": "VoltEngine_Manufacturer_Catalog_F2_F3.xlsx:Relays_IEC_IEEE",
        "ingested": datetime.now().isoformat()
    }
    relays.append(relay)
    print(f"  ADDED: {mfr} {model} {std} {curve}")

save_json(CATALOG_DIR / "relays.json", relays)
print(f"  Total relays: {len(relays)}")

print("\n=== BREAKERS ===")
ws = wb["Breakers_MCCB_ACB_VCB"]
breakers = load_existing(CATALOG_DIR / "breakers.json")
existing_keys = {(b.get("manufacturer"), b.get("class"), b.get("model"), b.get("rated_current_a")) for b in breakers if b.get("manufacturer")}

for row in ws.iter_rows(min_row=4, max_row=ws.max_row, values_only=True):
    if not row[0] or str(row[0]).startswith("Manufacturer"):
        continue
    mfr, cls, model, rated_a, rated_v, std, icu, ics, icm, inst_band, doc, source = row[:12]
    key = (mfr, cls, model, rated_a)
    if key in existing_keys:
        print(f"  SKIP existing: {key}")
        continue
    # Parse Icu/Ics to get a single rated_breaking_ka value
    breaking_ka = None
    if icu:
        vals = []
        for v in str(icu).split("/"):
            v = v.strip()
            # Handle ranges like "63-65" - take the max
            if '-' in v:
                try:
                    parts = v.split('-')
                    vals.append(float(parts[1].strip()))
                except:
                    pass
            else:
                try:
                    vals.append(float(v))
                except:
                    pass
        if vals:
            breaking_ka = max(vals)
    making_ka = None
    if icm:
        vals = []
        for v in str(icm).split("/"):
            v = v.strip()
            # Handle ranges like "63-65" - take the max
            if '-' in v:
                try:
                    parts = v.split('-')
                    vals.append(float(parts[1].strip()))
                except:
                    pass
            else:
                try:
                    vals.append(float(v))
                except:
                    pass
        if vals:
            making_ka = max(vals)
    breaker = {
        "type": "breaker",
        "id": f"cb-{slugify(mfr)}-{slugify(cls)}-{slugify(model)}-{rated_a}".replace('--','-'),
        "name": f"{rated_a} A {clean_val(cls)} {clean_val(model)}, {breaking_ka} kA" if breaking_ka else f"{rated_a} A {clean_val(cls)} {clean_val(model)}",
        "manufacturer": clean_val(mfr),
        "class": clean_val(cls),
        "model": clean_val(model),
        "rated_current_a": rated_a,
        "rated_breaking_ka": breaking_ka,
        "rated_making_ka": making_ka,
        "voltage_kv": rated_v / 1000 if rated_v else 0.415,
        "standard": clean_val(std),
        "ics_percent_or_ka": clean_val(ics),
        "instantaneous_band": clean_val(inst_band),
        "document_ref": clean_val(doc),
        "source_link": clean_val(source),
        "data_quality": "verified",
        "provenance": "VoltEngine_Manufacturer_Catalog_F2_F3.xlsx:Breakers_MCCB_ACB_VCB",
        "ingested": datetime.now().isoformat()
    }
    breakers.append(breaker)
    print(f"  ADDED: {mfr} {cls} {model} {rated_a}A")

save_json(CATALOG_DIR / "breakers.json", breakers)
print(f"  Total breakers: {len(breakers)}")

print("\n=== CABLES ===")
ws = wb["Cables_LV_MV"]
cables = load_existing(CATALOG_DIR / "cables.json")
existing_keys = {(c.get("manufacturer"), c.get("construction"), c.get("size_mm2")) for c in cables if c.get("manufacturer")}

for row in ws.iter_rows(min_row=4, max_row=ws.max_row, values_only=True):
    if not row[0] or str(row[0]).startswith("Manufacturer"):
        continue
    mfr, construction, size, r_dc, r_ac, x_50, c_uf, amp_ground, amp_air, sc_1s, source = row[:11]
    key = (mfr, construction, size)
    if key in existing_keys:
        print(f"  SKIP existing: {key}")
        continue
    # Determine conductor, insulation, cores, voltage from construction string
    cond = "Cu" if "Cu" in str(construction) else ("Al" if "Al" in str(construction) else "Cu")
    insul = "XLPE" if "XLPE" in str(construction) else ("PVC" if "PVC" in str(construction) else "XLPE")
    cores = 3 if "3C" in str(construction) or "3x" in str(size) else 4
    # Parse voltage from construction
    rated_kv = 1.0
    if "11 kV" in str(construction) or "6.35/11" in str(construction):
        rated_kv = 11.0
    elif "33 kV" in str(construction) or "19/33" in str(construction):
        rated_kv = 33.0
    elif "0.6/1" in str(construction) or "1.1 kV" in str(construction):
        rated_kv = 1.0
    
    cable = {
        "type": "cable",
        "id": f"cbl-{slugify(mfr)}-{slugify(construction)}-{slugify(size)}",
        "name": f"{construction} {size}",
        "standard": "IEC_60502-1" if "IEC 60502" in str(source) else ("IS_7098" if "IS 7098" in str(source) else "IEC_60502-1"),
        "conductor": cond,
        "insulation": insul,
        "size_mm2": size,
        "cores": cores,
        "r_ohm_per_km": r_ac if r_ac else r_dc,
        "x_ohm_per_km": x_50,
        "c_nf_per_km": c_uf * 1000 if c_uf else 0,
        "max_i_ka": sc_1s,
        "rated_kv": rated_kv,
        "installation_basis": f"Manufacturer table; {source}",
        "manufacturer": clean_val(mfr),
        "construction": clean_val(construction),
        "r_dc20_ohm_km": r_dc,
        "r_ac90_ohm_km": r_ac,
        "x_50hz_ohm_km": x_50,
        "c_uf_km": c_uf,
        "ampacity_ground_a": amp_ground,
        "ampacity_air_a": amp_air,
        "sc_1s_ka": sc_1s,
        "source_link": clean_val(source),
        "data_quality": "verified",
        "provenance": "VoltEngine_Manufacturer_Catalog_F2_F3.xlsx:Cables_LV_MV",
        "ingested": datetime.now().isoformat()
    }
    cables.append(cable)
    print(f"  ADDED: {mfr} {construction} {size}mm2")

save_json(CATALOG_DIR / "cables.json", cables)
print(f"  Total cables: {len(cables)}")

print("\n=== TRANSFORMERS ===")
ws = wb["Transformers"]
transformers = load_existing(CATALOG_DIR / "transformers.json")
existing_keys = {(t.get("manufacturer"), t.get("series"), t.get("voltage_class_kv"), t.get("rating_kva")) for t in transformers if t.get("manufacturer")}

for row in ws.iter_rows(min_row=4, max_row=ws.max_row, values_only=True):
    if not row[0] or str(row[0]).startswith("Manufacturer"):
        continue
    mfr, series, voltage, rating, uk, p0, pk, vector, notes, source = row[:10]
    key = (mfr, series, voltage, rating)
    if key in existing_keys:
        print(f"  SKIP existing: {key}")
        continue
    # Parse voltage class
    hv_kv = 11.0
    lv_kv = 0.415
    if "33" in str(voltage) or "35" in str(voltage):
        hv_kv = 33.0
    elif "12" in str(voltage):
        hv_kv = 11.0  # 12kV class
    tx = {
        "type": "transformer",
        "id": f"tx-{slugify(mfr)}-{slugify(series)}-{hv_kv}-{lv_kv}-{rating}".replace('.', '-'),
        "name": f"{rating} kVA {hv_kv}/{lv_kv} kV {series}",
        "sn_mva": rating / 1000,
        "vn_hv_kv": hv_kv,
        "vn_lv_kv": lv_kv,
        "vk_percent": uk,
        "vkr_percent": (p0 / pk * 100) if pk else None,
        "pfe_kw": p0 / 1000 if p0 else None,
        "i0_percent": None,
        "vector_group": clean_val(vector),
        "shift_degree": 330 if "Dyn11" in str(vector) else 0,
        "tap_range": {
            "min_percent": -5,
            "max_percent": 5,
            "step_percent": 2.5
        },
        "manufacturer": clean_val(mfr),
        "series": clean_val(series),
        "voltage_class_kv": clean_val(voltage),
        "rating_kva": rating,
        "uk_percent": uk,
        "p0_no_load_loss_w": p0,
        "pk_load_loss_w": pk,
        "notes": clean_val(notes),
        "source_link": clean_val(source),
        "data_quality": "verified",
        "provenance": "VoltEngine_Manufacturer_Catalog_F2_F3.xlsx:Transformers",
        "ingested": datetime.now().isoformat()
    }
    transformers.append(tx)
    print(f"  ADDED: {mfr} {series} {voltage} {rating}kVA")

save_json(CATALOG_DIR / "transformers.json", transformers)
print(f"  Total transformers: {len(transformers)}")

print("\n=== DERATING ===")
ws = wb["Cable_Derating_kFactors"]
derating = load_existing(RATES_DIR / "derating.json")
existing_keys = {(d.get("standard"), d.get("parameter_type"), d.get("insulation"), d.get("t1_t2")) for d in derating if d.get("standard")}

for row in ws.iter_rows(min_row=4, max_row=ws.max_row, values_only=True):
    if not row[0] or str(row[0]).startswith("Standard"):
        continue
    std, param_type, insulation, t1_t2, cu_val, al_val, steel_val, clause, source = row[:9]
    key = (std, param_type, insulation, t1_t2)
    if key in existing_keys:
        print(f"  SKIP existing: {key}")
        continue
    d = {
        "standard": clean_val(std),
        "parameter_type": clean_val(param_type),
        "insulation": clean_val(insulation),
        "t1_t2": clean_val(t1_t2),
        "cu_value": cu_val,
        "al_value": al_val,
        "steel_value": steel_val,
        "clause": clean_val(clause),
        "source_link": clean_val(source),
        "provenance": "VoltEngine_Manufacturer_Catalog_F2_F3.xlsx:Cable_Derating_kFactors",
        "ingested": datetime.now().isoformat()
    }
    derating.append(d)
    print(f"  ADDED: {std} {param_type} {insulation}")

save_json(RATES_DIR / "derating.json", derating)
print(f"  Total derating: {len(derating)}")

print("\n=== FUSES ===")
ws = wb["Fuses_Inverters"]
fuses = load_existing(CATALOG_DIR / "fuses.json")
existing_keys = {(f.get("category"), f.get("manufacturer"), f.get("model")) for f in fuses if f.get("category")}

for row in ws.iter_rows(min_row=4, max_row=ws.max_row, values_only=True):
    if not row[0] or str(row[0]).startswith("Category"):
        continue
    cat, mfr, model, voltage, current, ik, ik20, ip, ocpd, doc, source = row[:11]
    key = (cat, mfr, model)
    if key in existing_keys:
        print(f"  SKIP existing: {key}")
        continue
    fuse = {
        "type": "fuse",
        "id": f"fuse-{slugify(cat)}-{slugify(mfr)}-{slugify(model)}",
        "name": f"{mfr} {model} {cat}",
        "category": clean_val(cat),
        "manufacturer": clean_val(mfr),
        "model": clean_val(model),
        "rated_voltage_v": voltage,
        "max_output_rated_current_a": current,
        "ik_100ms_i1": clean_val(ik),
        "ik_20ms": ik20,
        "ip_peak_a": ip,
        "rec_ocpd_notes": clean_val(ocpd),
        "document_ref": clean_val(doc),
        "source_link": clean_val(source),
        "data_quality": "verified",
        "provenance": "VoltEngine_Manufacturer_Catalog_F2_F3.xlsx:Fuses_Inverters",
        "ingested": datetime.now().isoformat()
    }
    fuses.append(fuse)
    print(f"  ADDED: {cat} {mfr} {model}")

save_json(CATALOG_DIR / "fuses.json", fuses)
print(f"  Total fuses: {len(fuses)}")

print("\n=== VALIDATION ORACLES (V2, V4, G1) ===")
# Read validation oracles Excel
wb2 = openpyxl.load_workbook(ROOT / "datasheets" / "VoltEngine_Validation_Oracles_V2_V4_G1.xlsx", data_only=True)

# V2 - ETAP worked examples
if "V2_ETAP_Examples" in wb2.sheetnames:
    ws = wb2["V2_ETAP_Examples"]
    v2 = load_existing(VALIDATION_DIR / "etap_worked_examples.json")
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, values_only=True):
        if not row[0]:
            continue
        example = {
            "name": clean_val(row[0]),
            "description": clean_val(row[1]),
            "network_json": clean_val(row[2]),
            "expected_results": clean_val(row[3]),
            "etap_file_ref": clean_val(row[4]),
            "source": clean_val(row[5]),
            "provenance": "VoltEngine_Validation_Oracles_V2_V4_G1.xlsx:V2_ETAP_Examples",
            "ingested": datetime.now().isoformat()
        }
        v2.append(example)
    save_json(VALIDATION_DIR / "etap_worked_examples.json", v2)
    print(f"  V2 ETAP examples: {len(v2)}")

# V4 - Short-circuit duty corpus
if "V4_SC_Duty" in wb2.sheetnames:
    ws = wb2["V4_SC_Duty"]
    v4 = load_existing(VALIDATION_DIR / "sc_duty_corpus.json")
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, values_only=True):
        if not row[0]:
            continue
        case = {
            "name": clean_val(row[0]),
            "network_json": clean_val(row[1]),
            "fault_bus": clean_val(row[2]),
            "expected_ik_ka": row[3],
            "expected_ip_ka": row[4],
            "psse_raw_ref": clean_val(row[5]),
            "source": clean_val(row[6]),
            "provenance": "VoltEngine_Validation_Oracles_V2_V4_G1.xlsx:V4_SC_Duty",
            "ingested": datetime.now().isoformat()
        }
        v4.append(case)
    save_json(VALIDATION_DIR / "sc_duty_corpus.json", v4)
    print(f"  V4 SC duty cases: {len(v4)}")

# G1 - LLM verification prompts
if "G1_LLM_Prompts" in wb2.sheetnames:
    ws = wb2["G1_LLM_Prompts"]
    g1 = load_existing(VALIDATION_DIR / "llm_verification_prompts.json")
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, values_only=True):
        if not row[0]:
            continue
        prompt = {
            "id": clean_val(row[0]),
            "category": clean_val(row[1]),
            "prompt_template": clean_val(row[2]),
            "expected_output_schema": clean_val(row[3]),
            "notes": clean_val(row[4]),
            "provenance": "VoltEngine_Validation_Oracles_V2_V4_G1.xlsx:G1_LLM_Prompts",
            "ingested": datetime.now().isoformat()
        }
        g1.append(prompt)
    save_json(VALIDATION_DIR / "llm_verification_prompts.json", g1)
    print(f"  G1 LLM prompts: {len(g1)}")

print("\n=== DONE ===")
print("All F2/F3 catalog data and V2/V4/G1 validation oracles ingested.")