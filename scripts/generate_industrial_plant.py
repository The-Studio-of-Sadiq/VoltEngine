import json
from pathlib import Path

buses = []
ext = []
tr = []
lines = []
loads = []
sg = []
switches = []
shunts = []

def bus(bid, vn, x, y):
    buses.append({"id": bid, "name": bid, "kind": "busbar", "vn_kv": vn, "layout": {"x": x, "y": y}})

for i in (1,2):
    b = "G%d_33" % i; bus(b, 33, 100*i, 0)
    g = "grid%d" % i; ext.append({"id": g, "name": g, "bus": b, "vm_pu": 1.0, "s_sc_max_mva": 500, "s_sc_min_mva": 250, "rx_max": 0.1, "rx_min": 0.1, "layout": {"x": 100*i, "y": -40}})
for i in (1,2):
    lb = "B%d_11" % i; bus(lb, 11, 100*i, 80)
    tid = "T%d" % i; tr.append({"id": tid, "name": tid, "hv_bus": "G%d_33" % i, "lv_bus": lb, "sn_mva": 20, "vn_hv_kv": 33, "vn_lv_kv": 11, "vk_percent": 10, "vkr_percent": 0.5, "pfe_kw": 20, "i0_percent": 0.5, "vector_group": "Dyn11", "layout": {"x": 100*i, "y": 40}})

switches.append({"id": "CB_COUP", "name": "Coupler", "kind": "CB", "bus": "B1_11", "element_type": "bus", "element": "B2_11", "closed": True, "layout": {"x": 150, "y": 80}})

idx = 0
for sec in (1,2):
    for n in range(1, 13):
        idx += 1
        hv = "SUB%d_11" % idx; lv = "SUB%d_04" % idx
        bus(hv, 11, 100*sec + n*30, 160)
        bus(lv, 0.4, 100*sec + n*30, 240)
        tid = "TSUB%d" % idx
        tr.append({"id": tid, "name": tid, "hv_bus": "B%d_11" % sec, "lv_bus": lv, "sn_mva": 2, "vn_hv_kv": 11, "vn_lv_kv": 0.4, "vk_percent": 6, "vkr_percent": 0.6, "pfe_kw": 4, "i0_percent": 1, "vector_group": "Dyn11", "layout": {"x": 100*sec + n*30, "y": 120}})
        loads.append({"id": "L%d" % idx, "name": "Load %d" % idx, "bus": lv, "p_mw": 0.08, "q_mvar": 0.04, "layout": {"x": 100*sec + n*30, "y": 280}})
        if idx % 3 == 0:
            sg.append({"id": "PV%d" % idx, "name": "PV %d" % idx, "bus": lv, "p_mw": 0.2, "q_mvar": 0.0, "layout": {"x": 100*sec + n*30 + 10, "y": 300}})

for i in range(1, 6):
    shunts.append({"id": "SH%d" % i, "name": "Shunt %d" % i, "bus": "B1_11", "q_mvar": 1.0, "layout": {"x": 50, "y": 120+i*20}})

for i in range(1, 4):
    loads.append({"id": "LM%d" % i, "name": "Large motor %d" % i, "bus": "B2_11", "p_mw": 0.8, "q_mvar": 0.4, "layout": {"x": 200+i*30, "y": 120}})

sg.append({"id": "GEN1", "name": "Standby gen", "bus": "B1_11", "p_mw": 5.0, "q_mvar": 0.0, "layout": {"x": 100, "y": 60}})

grid = {
    "schema_version": "1.1",
    "id": "industrial-plant",
    "name": "Industrial plant (example)",
    "frequency_hz": 50,
    "standards_pack": {"id": "pack-iec-global", "version": "1.0.0"},
    "buses": buses,
    "external_grids": ext,
    "transformers": tr,
    "lines": lines,
    "loads": loads,
    "static_generators": sg,
    "switches": switches,
    "shunts": shunts,
}

Path("examples/industrial_plant.volt.json").write_text(json.dumps(grid, indent=2))
print("buses", len(buses))
