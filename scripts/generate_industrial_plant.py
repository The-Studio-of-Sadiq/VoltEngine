"""Generate the invented 33/11/0.4 kV industrial plant example network.

Writes ``examples/industrial_plant.volt.json`` using catalog equipment from
``standards/packs/pack-iec-global/catalog/``. All values are typical
engineering assumptions for an invented plant, not manufacturer data.

Run from the repo root:
    python scripts/generate_industrial_plant.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CORE_SRC = REPO_ROOT / "core" / "src"
if str(CORE_SRC) not in sys.path:
    sys.path.insert(0, str(CORE_SRC))

from voltengine.cgm.models import VoltGrid  # noqa: E402

CATALOG_DIR = REPO_ROOT / "standards" / "packs" / "pack-iec-global" / "catalog"
OUT_PATH = REPO_ROOT / "examples" / "industrial_plant.volt.json"


def _load_catalog(filename: str) -> dict[str, dict]:
    items = json.loads((CATALOG_DIR / filename).read_text(encoding="utf-8"))
    return {item["id"]: item for item in items if "id" in item}


def _substation_specs() -> list[dict]:
    """Ten 11/0.4 kV substations (5 on Section A, 5 on Section B), 2-3 MCCs each."""
    return [
        # Section A (B1_11)
        {
            "id": 1,
            "section": 1,
            "tx_ref": "tx-iec-11-0415-2000",
            "lv_acb": ("cb-siemens-acb-3wl1-size-ii-3wl12-n-s-h-c-800-4000", 3200.0),
            "mcc_cb": ("cb-siemens-acb-3wl1-size-i-3wl11-n-s-h-630-2000", 800.0),
            "cable_11_ref": "cbl-ampo-cable-6-35-11-kv-3c-cu-xlpe-swa-pvc-iec-60502-2-3x95",
            "cable_11_km": 0.14,
            "main_load": (0.18, 0.07, 4),
            "pv": ("inv-pv-150kw", 0.12, 0.15),
            "mccs": [
                ("cbl-iec-cu-xlpe-4c-240", 0.045, 2, 0.22, 0.13, 0.05, 5),
                ("cbl-iec-cu-xlpe-4c-240", 0.055, 2, 0.20, 0.13, 0.05, 4),
                ("cbl-iec-cu-xlpe-4c-240", 0.050, 2, 0.18, 0.12, 0.05, 4),
            ],
        },
        {
            "id": 2,
            "section": 1,
            "tx_ref": "tx-iec-11-0415-2000",
            "lv_acb": ("cb-siemens-acb-3wl1-size-ii-3wl12-n-s-h-c-800-4000", 3200.0),
            "mcc_cb": ("cb-siemens-acb-3wl1-size-i-3wl11-n-s-h-630-2000", 800.0),
            "cable_11_ref": "cbl-ampo-cable-6-35-11-kv-3c-cu-xlpe-swa-pvc-iec-60502-2-3x95",
            "cable_11_km": 0.18,
            "main_load": (0.20, 0.08, 4),
            "pv": None,
            "mccs": [
                ("cbl-iec-cu-xlpe-4c-240", 0.040, 2, 0.22, 0.13, 0.05, 5),
                ("cbl-iec-cu-xlpe-4c-240", 0.050, 2, 0.20, 0.12, 0.05, 4),
                ("cbl-iec-cu-xlpe-4c-240", 0.060, 2, 0.18, 0.12, 0.05, 4),
            ],
        },
        {
            "id": 3,
            "section": 1,
            "tx_ref": "tx-iec-11-0415-1600",
            "lv_acb": ("cb-acb-2500", 2500.0),
            "mcc_cb": ("cb-acb-800", 800.0),
            "cable_11_ref": "cbl-ampo-cable-6-35-11-kv-3c-cu-xlpe-swa-pvc-iec-60502-2-3x95",
            "cable_11_km": 0.22,
            "main_load": (0.14, 0.06, 3),
            "pv": ("inv-pv-150kw", 0.12, 0.15),
            "mccs": [
                ("cbl-iec-cu-xlpe-4c-240", 0.045, 2, 0.20, 0.12, 0.05, 4),
                ("cbl-iec-cu-xlpe-4c-150", 0.055, 2, 0.16, 0.10, 0.04, 3),
                ("cbl-iec-cu-xlpe-4c-150", 0.065, 2, 0.14, 0.10, 0.04, 3),
            ],
        },
        {
            "id": 4,
            "section": 1,
            "tx_ref": "tx-iec-11-0415-1600",
            "lv_acb": ("cb-acb-2500", 2500.0),
            "mcc_cb": ("cb-acb-800", 800.0),
            "cable_11_ref": "cbl-ampo-cable-6-35-11-kv-3c-cu-xlpe-swa-pvc-iec-60502-2-3x70",
            "cable_11_km": 0.25,
            "main_load": (0.18, 0.07, 4),
            "pv": None,
            "mccs": [
                ("cbl-iec-cu-xlpe-4c-240", 0.050, 2, 0.22, 0.15, 0.06, 4),
                ("cbl-iec-cu-xlpe-4c-240", 0.060, 2, 0.20, 0.14, 0.06, 4),
            ],
        },
        {
            "id": 5,
            "section": 1,
            "tx_ref": "tx-iec-11-0415-1250",
            "lv_acb": ("cb-acb-2000", 2000.0),
            "mcc_cb": ("cb-mccb-630", 630.0),
            "cable_11_ref": "cbl-ampo-cable-6-35-11-kv-3c-cu-xlpe-swa-pvc-iec-60502-2-3x70",
            "cable_11_km": 0.30,
            "main_load": (0.14, 0.06, 3),
            "pv": None,
            "mccs": [
                ("cbl-iec-cu-xlpe-4c-240", 0.045, 2, 0.18, 0.12, 0.05, 3),
                ("cbl-iec-cu-xlpe-4c-150", 0.055, 2, 0.15, 0.10, 0.04, 3),
            ],
        },
        # Section B (B2_11)
        {
            "id": 6,
            "section": 2,
            "tx_ref": "tx-iec-11-0415-2000",
            "lv_acb": ("cb-siemens-acb-3wl1-size-ii-3wl12-n-s-h-c-800-4000", 3200.0),
            "mcc_cb": ("cb-siemens-acb-3wl1-size-i-3wl11-n-s-h-630-2000", 800.0),
            "cable_11_ref": "cbl-ampo-cable-6-35-11-kv-3c-cu-xlpe-swa-pvc-iec-60502-2-3x95",
            "cable_11_km": 0.15,
            "main_load": (0.22, 0.09, 4),
            "pv": ("inv-pv-250kw", 0.20, 0.25),
            "mccs": [
                ("cbl-iec-cu-xlpe-4c-240", 0.045, 2, 0.22, 0.13, 0.05, 5),
                ("cbl-iec-cu-xlpe-4c-240", 0.055, 2, 0.22, 0.14, 0.06, 4),
                ("cbl-iec-cu-xlpe-4c-240", 0.065, 2, 0.20, 0.13, 0.05, 4),
            ],
        },
        {
            "id": 7,
            "section": 2,
            "tx_ref": "tx-iec-11-0415-2000",
            "lv_acb": ("cb-siemens-acb-3wl1-size-ii-3wl12-n-s-h-c-800-4000", 3200.0),
            "mcc_cb": ("cb-siemens-acb-3wl1-size-i-3wl11-n-s-h-630-2000", 800.0),
            "cable_11_ref": "cbl-ampo-cable-6-35-11-kv-3c-cu-xlpe-swa-pvc-iec-60502-2-3x95",
            "cable_11_km": 0.20,
            "main_load": (0.20, 0.08, 4),
            "pv": None,
            "mccs": [
                ("cbl-iec-cu-xlpe-4c-240", 0.040, 2, 0.22, 0.13, 0.05, 5),
                ("cbl-iec-cu-xlpe-4c-240", 0.050, 2, 0.22, 0.13, 0.05, 4),
                ("cbl-iec-cu-xlpe-4c-240", 0.060, 2, 0.18, 0.12, 0.05, 4),
            ],
        },
        {
            "id": 8,
            "section": 2,
            "tx_ref": "tx-iec-11-0415-1600",
            "lv_acb": ("cb-acb-2500", 2500.0),
            "mcc_cb": ("cb-acb-800", 800.0),
            "cable_11_ref": "cbl-ampo-cable-6-35-11-kv-3c-cu-xlpe-swa-pvc-iec-60502-2-3x95",
            "cable_11_km": 0.24,
            "main_load": (0.14, 0.06, 3),
            "pv": ("inv-pv-100kw", 0.08, 0.10),
            "mccs": [
                ("cbl-iec-cu-xlpe-4c-240", 0.045, 2, 0.18, 0.12, 0.05, 4),
                ("cbl-iec-cu-xlpe-4c-150", 0.055, 2, 0.16, 0.10, 0.04, 3),
                ("cbl-iec-cu-xlpe-4c-150", 0.065, 2, 0.14, 0.10, 0.04, 3),
            ],
        },
        {
            "id": 9,
            "section": 2,
            "tx_ref": "tx-iec-11-0415-1250",
            "lv_acb": ("cb-acb-2000", 2000.0),
            "mcc_cb": ("cb-mccb-630", 630.0),
            "cable_11_ref": "cbl-ampo-cable-6-35-11-kv-3c-cu-xlpe-swa-pvc-iec-60502-2-3x70",
            "cable_11_km": 0.28,
            "main_load": (0.15, 0.06, 3),
            "pv": None,
            "mccs": [
                ("cbl-iec-cu-xlpe-4c-240", 0.045, 2, 0.18, 0.12, 0.05, 3),
                ("cbl-iec-cu-xlpe-4c-150", 0.055, 2, 0.16, 0.11, 0.05, 3),
            ],
        },
        {
            "id": 10,
            "section": 2,
            "tx_ref": "tx-iec-11-0415-1000",
            "lv_acb": ("cb-acb-1600", 1600.0),
            "mcc_cb": ("cb-mccb-630", 630.0),
            "cable_11_ref": "cbl-ampo-cable-6-35-11-kv-3c-cu-xlpe-swa-pvc-iec-60502-2-3x70",
            "cable_11_km": 0.32,
            "main_load": (0.12, 0.05, 3),
            "pv": None,
            "mccs": [
                ("cbl-iec-cu-xlpe-4c-150", 0.045, 2, 0.14, 0.10, 0.04, 3),
                ("cbl-iec-cu-xlpe-4c-150", 0.055, 2, 0.12, 0.09, 0.04, 2),
            ],
        },
    ]


def build_industrial_plant() -> dict:
    """Build and validate the VoltGrid v1.1 dict for the industrial plant."""
    cables = _load_catalog("cables.json")
    transformers = _load_catalog("transformers.json")
    breakers = _load_catalog("breakers.json")
    inverters = _load_catalog("inverters.json")

    buses: list[dict] = []
    external_grids: list[dict] = []
    transformers_list: list[dict] = []
    lines: list[dict] = []
    loads: list[dict] = []
    static_generators: list[dict] = []
    generators: list[dict] = []
    motors: list[dict] = []
    shunts: list[dict] = []
    switches: list[dict] = []
    relays: list[dict] = []
    coordination_pairs: list[dict] = []

    # Layout grid:
    # Columns are spaced >= 200 px; rows are spaced 140 px apart (>= 120 px).
    # Every node (including breakers) sits on a 200 px x-grid and 140 px y-grid with no overlaps.
    # Every second substation hangs one tier lower, which halves the width of the drawing.
    sec_a_sub_x = [1400, 2000, 2600, 3200, 3800]
    sec_b_sub_x = [5400, 6000, 6600, 7200, 7800]
    lower_tier = 1260
    sub_x_by_id = {i + 1: sec_a_sub_x[i] for i in range(5)}
    sub_x_by_id.update({i + 6: sec_b_sub_x[i] for i in range(5)})

    y_ext = 40
    y_33 = 180
    y_cb_hv = 320
    y_tx_main = 460
    y_cb_inc = 600
    y_11 = 740
    y_cb_fdr = 880
    y_11_sub = 1020
    y_cb_sub_hv = 1160
    y_tx_sub = 1300
    y_cb_sub_lv = 1440
    y_04 = 1580
    y_cb_mcc = 1720
    y_mcc = 1860
    y_mcc_motor = 2000
    y_mcc_load = 2140

    def add_bus(bid: str, name: str, vn_kv: float, x: float, y: float, width: float | None = None, zone: str | None = None) -> None:
        layout: dict = {"x": float(x), "y": float(y)}
        if width is not None:
            layout["width"] = float(width)
        entry: dict = {"id": bid, "name": name, "kind": "busbar", "vn_kv": vn_kv, "layout": layout}
        if zone is not None:
            entry["zone"] = zone
        buses.append(entry)

    def add_cable(
        lid: str,
        name: str,
        from_bus: str,
        to_bus: str,
        length_km: float,
        cat_id: str,
        parallel: int = 1,
        failure_rate_per_km_year: float = 0.04,
        repair_time_h: float = 6.0,
    ) -> None:
        cat = cables[cat_id]
        r1 = float(cat["r_ohm_per_km"])
        x1 = float(cat["x_ohm_per_km"])
        c1 = float(cat["c_nf_per_km"])
        lines.append(
            {
                "id": lid,
                "name": name,
                "kind": "cable",
                "from_bus": from_bus,
                "to_bus": to_bus,
                "length_km": length_km,
                "r_ohm_per_km": r1,
                "x_ohm_per_km": x1,
                "c_nf_per_km": c1,
                "max_i_ka": float(cat["max_i_ka"]),
                "parallel": parallel,
                "r0_ohm_per_km": round(4.0 * r1, 4),
                "x0_ohm_per_km": round(4.0 * x1, 4),
                "c0_nf_per_km": c1,
                "endtemp_degree": 250.0,
                "catalog_ref": cat_id,
                "reliability": {
                    "failure_rate_per_km_year": failure_rate_per_km_year,
                    "repair_time_h": repair_time_h,
                    "switching_time_h": 0.5,
                },
            }
        )

    def add_breaker(
        sw_id: str,
        name: str,
        bus: str,
        element_type: str,
        element: str,
        cat_id: str,
        x: float,
        y: float,
        closed: bool = True,
        rated_current_override_a: float | None = None,
    ) -> None:
        cat = breakers[cat_id]
        if rated_current_override_a is not None:
            rated_i = float(rated_current_override_a)
        elif "rated_current_a" in cat:
            rated_i = float(cat["rated_current_a"])
        else:
            rated_i = float(cat["rated_current_range_a"][0])
        switches.append(
            {
                "id": sw_id,
                "name": name,
                "kind": "CB",
                "bus": bus,
                "element_type": element_type,
                "element": element,
                "closed": closed,
                "rated_breaking_ka": float(cat["rated_breaking_ka"]),
                "rated_making_ka": float(cat["rated_making_ka"]),
                "rated_current_a": rated_i,
                "catalog_ref": cat_id,
                "reliability": {
                    "failure_rate_per_year": 0.005,
                    "repair_time_h": 4.0,
                    "switching_time_h": 0.5,
                },
                "layout": {"x": float(x), "y": float(y)},
            }
        )

    def add_transformer(
        tid: str,
        name: str,
        hv_bus: str,
        lv_bus: str,
        cat_id: str,
        x: float,
        y: float,
        failure_rate_per_year: float = 0.01,
        repair_time_h: float = 24.0,
        switching_time_h: float = 1.0,
    ) -> None:
        cat = transformers[cat_id]
        tap_range = cat["tap_range"]
        step = float(tap_range["step_percent"])
        tap_min = int(round(float(tap_range["min_percent"]) / step))
        tap_max = int(round(float(tap_range["max_percent"]) / step))
        vk = float(cat["vk_percent"])
        vkr = float(cat["vkr_percent"])
        transformers_list.append(
            {
                "id": tid,
                "name": name,
                "hv_bus": hv_bus,
                "lv_bus": lv_bus,
                "sn_mva": float(cat["sn_mva"]),
                "vn_hv_kv": float(cat["vn_hv_kv"]),
                "vn_lv_kv": float(cat["vn_lv_kv"]),
                "vk_percent": vk,
                "vkr_percent": vkr,
                "pfe_kw": float(cat["pfe_kw"]),
                "i0_percent": float(cat["i0_percent"]),
                "vector_group": cat["vector_group"],
                "shift_degree": float(cat["shift_degree"]),
                "vk0_percent": vk,
                "vkr0_percent": vkr,
                "tap_side": "hv",
                "tap_neutral": 0,
                "tap_min": tap_min,
                "tap_max": tap_max,
                "tap_pos": 0,
                "tap_step_percent": step,
                "parallel": 1,
                "catalog_ref": cat_id,
                "reliability": {
                    "failure_rate_per_year": failure_rate_per_year,
                    "repair_time_h": repair_time_h,
                    "switching_time_h": switching_time_h,
                },
                "layout": {"x": float(x), "y": float(y)},
            }
        )

    # 33 kV grid infeeds & main 33/11 kV transformers
    infeed_x = {1: 2600, 2: 6600}
    for sec in (1, 2):
        cx = infeed_x[sec]
        g_bus = f"G{sec}_33"
        g_id = f"grid{sec}"
        b_11 = f"B{sec}_11"
        t_id = f"T{sec}"
        sec_label = "A" if sec == 1 else "B"

        external_grids.append(
            {
                "id": g_id,
                "name": f"33 kV Utility Infeed {sec_label}",
                "bus": g_bus,
                "vm_pu": 1.0,
                "va_degree": 0.0,
                "s_sc_max_mva": 500.0,
                "s_sc_min_mva": 250.0,
                "rx_max": 0.1,
                "rx_min": 0.12,
                "x0x_max": 1.0,
                "r0x0_max": 0.1,
                "reliability": {
                    "failure_rate_per_year": 0.05,
                    "repair_time_h": 2.0,
                    "switching_time_h": 0.25,
                },
                "layout": {"x": float(cx), "y": float(y_ext)},
            }
        )
        add_bus(g_bus, f"33 kV Busbar {sec_label}", 33.0, cx - 200, y_33, width=400, zone=f"HV-Sec{sec_label}")
        add_breaker(
            f"CB_{t_id}_HV",
            f"{t_id} HV transformer breaker",
            g_bus,
            "transformer",
            t_id,
            "cb-abb-vcb-vd4-12-17-5-24-36-40-5-kv-630-4000",
            cx,
            y_cb_hv,
            closed=True,
            rated_current_override_a=630.0,
        )
        add_transformer(
            t_id,
            f"Main Transformer {t_id} (20 MVA)",
            g_bus,
            b_11,
            "tx-iec-33-11-20000",
            cx,
            y_tx_main,
            failure_rate_per_year=0.015,
            repair_time_h=48.0,
            switching_time_h=0.5,
        )
        add_breaker(
            f"CB_{t_id}_LV",
            f"{t_id} 11 kV incomer",
            b_11,
            "transformer",
            t_id,
            "cb-vcb-11kv-1250",
            cx,
            y_cb_inc,
            closed=True,
        )

    # 11 kV switchboard sections and normally-open bus coupler
    add_bus("B1_11", "11 kV Switchboard Section A", 11.0, 100, y_11, width=4200, zone="MV-SecA")
    add_bus("B2_11", "11 kV Switchboard Section B", 11.0, 4900, y_11, width=4200, zone="MV-SecB")
    add_breaker(
        "CB_COUP",
        "11 kV bus coupler",
        "B1_11",
        "bus",
        "B2_11",
        "cb-vcb-11kv-1250",
        4600,
        y_11,
        closed=False,
    )

    # Capacitor banks on both 11 kV sections (negative q_mvar = supplies reactive power)
    shunts.append(
        {
            "id": "CAP1",
            "name": "11 kV Capacitor Bank A (2.2 Mvar)",
            "bus": "B1_11",
            "q_mvar": -2.2,
            "p_mw": 0.0,
            "vn_kv": 11.0,
            "reliability": {"failure_rate_per_year": 0.02, "repair_time_h": 8.0, "switching_time_h": 0.5},
            "layout": {"x": 2000.0, "y": float(y_tx_main)},
        }
    )
    shunts.append(
        {
            "id": "CAP2",
            "name": "11 kV Capacitor Bank B (2.0 Mvar)",
            "bus": "B2_11",
            "q_mvar": -2.0,
            "p_mw": 0.0,
            "vn_kv": 11.0,
            "reliability": {"failure_rate_per_year": 0.02, "repair_time_h": 8.0, "switching_time_h": 0.5},
            "layout": {"x": 7200.0, "y": float(y_tx_main)},
        }
    )

    # Standby 11 kV synchronous generator on Section A (off in normal operation)
    generators.append(
        {
            "id": "GEN1",
            "name": "Standby Diesel Generator (5 MVA)",
            "bus": "B1_11",
            "in_service": False,
            "p_mw": 4.0,
            "vm_pu": 1.0,
            "sn_mva": 5.0,
            "vn_kv": 11.0,
            "xdss_pu": 0.14,
            "rdss_ohm": 0.03,
            "cos_phi": 0.8,
            "min_q_mvar": -2.0,
            "max_q_mvar": 3.0,
            "slack": False,
            "xd_pu": 1.8,
            "xdp_pu": 0.22,
            "x2_pu": 0.16,
            "r2_pu": 0.015,
            "x0_pu": 0.08,
            "r0_pu": 0.008,
            "neutral_earthing": "isolated",
            "h_s": 2.5,
            "d_pu": 2.0,
            "t_dp0_s": 4.5,
            "t_dpp0_s": 0.035,
            "reliability": {"failure_rate_per_year": 0.05, "repair_time_h": 24.0, "switching_time_h": 0.5},
            "layout": {"x": 1400.0, "y": float(y_tx_main)},
        }
    )

    # Four 11 kV induction motors fed through 11 kV cables (2 on Sec A, 2 on Sec B)
    mv_motors = [
        ("M1", "Mill Drive Motor M1 (2.0 MW)", 1, 200, 2.0, 0.89, 96.0, 0.12),
        ("M2", "Compressor Motor M2 (1.5 MW)", 1, 600, 1.5, 0.88, 95.5, 0.15),
        ("M3", "Blower Motor M3 (1.8 MW)", 2, 8600, 1.8, 0.89, 95.8, 0.14),
        ("M4", "Process Pump Motor M4 (1.2 MW)", 2, 9000, 1.2, 0.88, 95.5, 0.18),
    ]
    for mid, mname, sec, mx, pn_mw, cosphi, eff_pct, length_km in mv_motors:
        b_11 = f"B{sec}_11"
        m_bus = f"{mid}_11"
        l_id = f"L_{mid}"
        sec_label = "A" if sec == 1 else "B"
        add_breaker(
            f"CB_{mid}_FDR",
            f"{mid} motor feeder",
            b_11,
            "line",
            l_id,
            "cb-vcb-11kv-630",
            mx,
            y_cb_fdr,
        )
        add_bus(m_bus, f"{mid} 11 kV Terminal", 11.0, mx - 80, y_11_sub, width=160, zone=f"MV-Sec{sec_label}")
        add_cable(
            l_id,
            f"Motor {mid} 11 kV feeder cable",
            b_11,
            m_bus,
            length_km,
            "cbl-ampo-cable-6-35-11-kv-3c-cu-xlpe-swa-pvc-iec-60502-2-3x95",
        )
        motors.append(
            {
                "id": mid,
                "name": mname,
                "bus": m_bus,
                "kind": "induction",
                "pn_mech_mw": pn_mw,
                "vn_kv": 11.0,
                "cos_phi": cosphi,
                "efficiency_percent": eff_pct,
                "loading_percent": 100.0,
                "lrc_pu": 6.0,
                "rx": 0.12,
                "poles": 4,
                "reliability": {"failure_rate_per_year": 0.03, "repair_time_h": 16.0, "switching_time_h": 0.5},
                "layout": {"x": float(mx), "y": float(y_tx_sub)},
            }
        )

    # Ten 11/0.4 kV substations and their MCC buses
    for sub in _substation_specs():
        sid = sub["id"]
        sec = sub["section"]
        sec_label = "A" if sec == 1 else "B"
        cx = sub_x_by_id[sid]
        dy = lower_tier if sid in (2, 4, 7, 9) else 0
        b_11 = f"B{sec}_11"
        sub_11 = f"SUB{sid}_11"
        sub_04 = f"SUB{sid}_04"
        fdr_id = f"L_SUB{sid}"
        tx_id = f"TSUB{sid}"

        add_breaker(
            f"CB_SUB{sid}_FDR",
            f"SUB{sid} 11 kV feeder",
            b_11,
            "line",
            fdr_id,
            "cb-vcb-11kv-630",
            cx,
            y_cb_fdr,
        )
        add_bus(sub_11, f"SUB{sid} 11 kV Bus", 11.0, cx - 100, y_11_sub + dy, width=200, zone=f"SUB{sid}")
        add_cable(
            fdr_id,
            f"SUB{sid} 11 kV feeder cable",
            b_11,
            sub_11,
            sub["cable_11_km"],
            sub["cable_11_ref"],
        )
        add_breaker(
            f"CB_SUB{sid}_TX_HV",
            f"SUB{sid} transformer HV",
            sub_11,
            "transformer",
            tx_id,
            "cb-vcb-11kv-630",
            cx,
            y_cb_sub_hv + dy,
        )
        add_transformer(
            tx_id,
            f"SUB{sid} transformer",
            sub_11,
            sub_04,
            sub["tx_ref"],
            cx,
            y_tx_sub + dy,
            failure_rate_per_year=0.01,
            repair_time_h=24.0,
            switching_time_h=1.0,
        )
        lv_acb_id, lv_acb_i = sub["lv_acb"]
        add_breaker(
            f"CB_SUB{sid}_TX_LV",
            f"SUB{sid} transformer LV incomer",
            sub_04,
            "transformer",
            tx_id,
            lv_acb_id,
            cx,
            y_cb_sub_lv + dy,
            rated_current_override_a=lv_acb_i,
        )
        add_bus(sub_04, f"SUB{sid} 0.4 kV Main Board", 0.4, cx - 460, y_04 + dy, width=920, zone=f"SUB{sid}")

        # Main board auxiliary / HVAC / lighting load
        p_main, q_main, cust_main = sub["main_load"]
        loads.append(
            {
                "id": f"L_SUB{sid}_AUX",
                "name": f"SUB{sid} Main Board Aux Load",
                "bus": sub_04,
                "p_mw": p_main,
                "q_mvar": q_main,
                "kind": "hvac",
                "customers": cust_main,
                "layout": {"x": float(cx - 400), "y": float(y_cb_mcc + dy)},
            }
        )

        if sub["pv"] is not None:
            inv_id, pv_p, pv_sn = sub["pv"]
            inv = inverters[inv_id]
            static_generators.append(
                {
                    "id": f"PV_SUB{sid}",
                    "name": f"SUB{sid} Rooftop PV ({int(inv['rated_power_kw'])} kW)",
                    "bus": sub_04,
                    "kind": "pv",
                    "p_mw": pv_p,
                    "q_mvar": 0.0,
                    "sn_mva": pv_sn,
                    "k_sc": 1.2,
                    "scaling": 1.0,
                    "catalog_ref": inv_id,
                    "reliability": {"failure_rate_per_year": 0.02, "repair_time_h": 12.0, "switching_time_h": 0.5},
                    "layout": {"x": float(cx + 400), "y": float(y_cb_mcc + dy)},
                }
            )

        mcc_offsets = (-200, 0, 200) if len(sub["mccs"]) == 3 else (-200, 200)
        for idx, (cbl_ref, cbl_km, par, m_mw, l_p, l_q, cust) in enumerate(sub["mccs"], start=1):
            mx = cx + mcc_offsets[idx - 1]
            mcc_bus = f"SUB{sid}_MCC{idx}"
            mcc_line = f"L_SUB{sid}_MCC{idx}"
            mcc_cb_id, mcc_cb_i = sub["mcc_cb"]
            add_breaker(
                f"CB_SUB{sid}_MCC{idx}",
                f"SUB{sid} MCC-{idx} feeder",
                sub_04,
                "line",
                mcc_line,
                mcc_cb_id,
                mx,
                y_cb_mcc + dy,
                rated_current_override_a=mcc_cb_i,
            )
            add_bus(mcc_bus, f"SUB{sid} MCC-{idx}", 0.4, mx - 70, y_mcc + dy, width=140, zone=f"SUB{sid}")
            add_cable(
                mcc_line,
                f"SUB{sid} MCC-{idx} feeder cable",
                sub_04,
                mcc_bus,
                cbl_km,
                cbl_ref,
                parallel=par,
                failure_rate_per_km_year=0.06,
                repair_time_h=4.0,
            )
            motors.append(
                {
                    "id": f"M_SUB{sid}_{idx}",
                    "name": f"SUB{sid} MCC-{idx} Motor Group",
                    "bus": mcc_bus,
                    "kind": "induction",
                    "pn_mech_mw": m_mw,
                    "vn_kv": 0.4,
                    "cos_phi": 0.85,
                    "efficiency_percent": 93.0,
                    "loading_percent": 100.0,
                    "lrc_pu": 6.0,
                    "rx": 0.42,
                    "poles": 4,
                    "reliability": {"failure_rate_per_year": 0.02, "repair_time_h": 8.0, "switching_time_h": 0.5},
                    "layout": {"x": float(mx), "y": float(y_mcc_motor + dy)},
                }
            )
            loads.append(
                {
                    "id": f"L_SUB{sid}_{idx}",
                    "name": f"SUB{sid} MCC-{idx} Process Load",
                    "bus": mcc_bus,
                    "p_mw": l_p,
                    "q_mvar": l_q,
                    "kind": "industrial",
                    "customers": cust,
                    "layout": {"x": float(mx), "y": float(y_mcc_load + dy)},
                }
            )

    # Phase (51) and ground (51N) overcurrent relays and coordination pairs
    relays.extend(
        [
            {
                "id": "R_B1_INC",
                "name": "Section A 11 kV Incomer (51)",
                "bus": "B1_11",
                "element": "T1",
                "ct_primary_a": 1250.0,
                "ct_secondary_a": 5.0,
                "curve": "iec_standard_inverse",
                "pickup_a": 1000.0,
                "tms": 0.45,
            },
            {
                "id": "R_SUB1_FDR",
                "name": "SUB1 11 kV Feeder (51)",
                "bus": "SUB1_11",
                "element": "L_SUB1",
                "ct_primary_a": 200.0,
                "ct_secondary_a": 5.0,
                "curve": "iec_very_inverse",
                "pickup_a": 160.0,
                "tms": 0.20,
            },
            {
                "id": "R_M1_FDR",
                "name": "Motor M1 11 kV Feeder (51)",
                "bus": "M1_11",
                "element": "L_M1",
                "ct_primary_a": 200.0,
                "ct_secondary_a": 5.0,
                "curve": "iec_very_inverse",
                "pickup_a": 180.0,
                "tms": 0.15,
            },
            {
                "id": "R_B2_INC",
                "name": "Section B 11 kV Incomer (51)",
                "bus": "B2_11",
                "element": "T2",
                "ct_primary_a": 1250.0,
                "ct_secondary_a": 5.0,
                "curve": "iec_standard_inverse",
                "pickup_a": 1000.0,
                "tms": 0.45,
            },
            {
                "id": "R_SUB6_FDR",
                "name": "SUB6 11 kV Feeder (51)",
                "bus": "SUB6_11",
                "element": "L_SUB6",
                "ct_primary_a": 200.0,
                "ct_secondary_a": 5.0,
                "curve": "iec_very_inverse",
                "pickup_a": 160.0,
                "tms": 0.20,
            },
            {
                "id": "R_SUB1_LV",
                "name": "SUB1 0.4 kV Incomer (51)",
                "bus": "SUB1_04",
                "element": "TSUB1",
                "ct_primary_a": 3200.0,
                "ct_secondary_a": 5.0,
                "curve": "iec_standard_inverse",
                "pickup_a": 2800.0,
                "tms": 0.35,
            },
            {
                "id": "R_SUB1_MCC1",
                "name": "SUB1 MCC-1 Feeder (51)",
                "bus": "SUB1_MCC1",
                "element": "L_SUB1_MCC1",
                "ct_primary_a": 800.0,
                "ct_secondary_a": 5.0,
                "curve": "iec_very_inverse",
                "pickup_a": 640.0,
                "tms": 0.15,
            },
            {
                "id": "R_SUB1_LV_EF",
                "name": "SUB1 0.4 kV Incomer Earth Fault (51N)",
                "bus": "SUB1_04",
                "element": "TSUB1",
                "ct_primary_a": 3200.0,
                "ct_secondary_a": 5.0,
                "curve": "iec_standard_inverse",
                "pickup_a": 640.0,
                "tms": 0.35,
            },
            {
                "id": "R_SUB1_MCC1_EF",
                "name": "SUB1 MCC-1 Earth Fault (51N)",
                "bus": "SUB1_MCC1",
                "element": "L_SUB1_MCC1",
                "ct_primary_a": 800.0,
                "ct_secondary_a": 5.0,
                "curve": "iec_very_inverse",
                "pickup_a": 160.0,
                "tms": 0.15,
            },
        ]
    )
    coordination_pairs.extend(
        [
            {"id": "PAIR_B1_SUB1", "upstream_relay": "R_B1_INC", "downstream_relay": "R_SUB1_FDR", "required_cti_s": 0.30},
            {"id": "PAIR_B1_M1", "upstream_relay": "R_B1_INC", "downstream_relay": "R_M1_FDR", "required_cti_s": 0.30},
            {"id": "PAIR_B2_SUB6", "upstream_relay": "R_B2_INC", "downstream_relay": "R_SUB6_FDR", "required_cti_s": 0.30},
            {"id": "PAIR_SUB1_LV_MCC1", "upstream_relay": "R_SUB1_LV", "downstream_relay": "R_SUB1_MCC1", "required_cti_s": 0.30},
            {"id": "PAIR_SUB1_EF_MCC1", "upstream_relay": "R_SUB1_LV_EF", "downstream_relay": "R_SUB1_MCC1_EF", "required_cti_s": 0.30},
        ]
    )

    grid_dict = {
        "schema_version": "1.1",
        "id": "industrial-plant",
        "name": "Industrial plant (example)",
        "description": (
            "Invented 33/11/0.4 kV industrial plant distribution network for VoltEngine "
            "studies and testing. All ratings, impedances, loads, protection settings, "
            "and reliability parameters are typical engineering values, not manufacturer data."
        ),
        "frequency_hz": 50,
        "sn_mva": 1.0,
        "standards_pack": {"id": "pack-iec-global", "version": "1.0.0"},
        "buses": buses,
        "external_grids": external_grids,
        "lines": lines,
        "transformers": transformers_list,
        "loads": loads,
        "static_generators": static_generators,
        "generators": generators,
        "motors": motors,
        "shunts": shunts,
        "switches": switches,
        "relays": relays,
        "coordination_pairs": coordination_pairs,
    }
    validated = VoltGrid.model_validate(grid_dict)
    return validated.model_dump(mode="json")


def main() -> None:
    data = build_industrial_plant()
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    with OUT_PATH.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print(f"Wrote {OUT_PATH} ({len(data['buses'])} buses)")


if __name__ == "__main__":
    main()
