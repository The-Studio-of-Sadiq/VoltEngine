"""Three-phase unbalanced load flow via pandapower runpp_3ph.

Loads with per-phase values (p_a_mw ...) or a phase subset (phases "a", "ab" ...)
become pandapower asymmetric loads; ``connection == "delta"`` uses pandapower's
delta type, where the a/b/c values are the ab/bc/ca branches. Other injections
stay balanced. Needs zero-sequence data (external grid x0x/r0x0, line r0/x0/c0,
transformer vector group and vk0); missing data is reported, not guessed.
Results: phase voltages, VUF = |V2|/|V1| (IEC 61000-2-12 style) and LVUR
(NEMA MG 1: max deviation from the average phase voltage / average).
"""
import numpy as np
import pandapower as pp

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.pandapower_bridge import to_pandapower


def run_unbalanced_load_flow(grid: VoltGrid, vuf_limit_percent: float = 2.0) -> dict:
    net, ids = to_pandapower(grid, mode="load_flow")
    for load in grid.loads:
        if load.id not in ids.forward:
            continue
        _, idx = ids.forward[load.id]
        net.load.at[idx, "in_service"] = False
        phases = [p for p in "abc" if p in load.phases]
        split = (load.p_a_mw, load.p_b_mw, load.p_c_mw, load.q_a_mvar, load.q_b_mvar, load.q_c_mvar)
        if any(x is not None for x in split):
            ps = [load.p_a_mw or 0.0, load.p_b_mw or 0.0, load.p_c_mw or 0.0]
            qs = [load.q_a_mvar or 0.0, load.q_b_mvar or 0.0, load.q_c_mvar or 0.0]
        else:
            ps = [load.p_mw / len(phases) if p in phases else 0.0 for p in "abc"]
            qs = [load.q_mvar / len(phases) if p in phases else 0.0 for p in "abc"]
        pp.create_asymmetric_load(net, bus=ids.pp_ref(load.bus), type=load.connection, p_a_mw=ps[0]*load.scaling, p_b_mw=ps[1]*load.scaling, p_c_mw=ps[2]*load.scaling, q_a_mvar=qs[0]*load.scaling, q_b_mvar=qs[1]*load.scaling, q_c_mvar=qs[2]*load.scaling, name=load.name, in_service=load.in_service)
    try:
        pp.runpp_3ph(net, calculate_voltage_angles=True)
    except Exception as exc:  # pandapower raises KeyError/LoadflowNotConverged/... on bad 3ph data
        return {"study": "unbalanced_lf", "converged": False, "solver": "pandapower runpp_3ph",
                "solver_version": pp.__version__, "buses": {}, "branch_currents": {}, "neutral_currents_ka": {},
                "neutral_current_available": False,
                "messages": [f"Three-phase load flow failed ({type(exc).__name__}: {exc}). Check zero-sequence data: "
                             "external grid x0x_max/r0x0_max, line r0/x0/c0 per km, transformer vector group and vk0."]}
    buses = {}
    for bus in grid.buses:
        i = ids.pp_ref(bus.id)
        abc = [(float(net.res_bus_3ph.at[i, f"vm_{p}_pu"]), float(net.res_bus_3ph.at[i, f"va_{p}_degree"])) for p in "abc"]
        v = np.array([m*np.exp(1j*np.deg2rad(a)) for m, a in abc]); alpha = np.exp(2j*np.pi/3)
        v1 = (v[0] + alpha*v[1] + alpha**2*v[2])/3
        v2 = (v[0] + alpha**2*v[1] + alpha*v[2])/3
        vuf = 100*abs(v2)/abs(v1) if abs(v1) else None
        lvur = 100*(max(x[0] for x in abc)-min(x[0] for x in abc))/np.mean([x[0] for x in abc])
        buses[bus.id] = {**{f"vm_{p}_pu": abc[j][0] for j,p in enumerate("abc")}, **{f"va_{p}_degree": abc[j][1] for j,p in enumerate("abc")}, "vuf_percent": vuf, "lvur_percent": float(lvur), "vuf_limit_percent": vuf_limit_percent, "vuf_exceeds_limit": vuf is not None and vuf > vuf_limit_percent}
    branches, neutral = {}, {}
    for element in grid.lines:
        if element.id not in ids.forward:
            continue
        idx = ids.pp_ref(element.id)
        row = net.res_line_3ph.loc[idx]
        branches[element.id] = {f"i_{p}_ka": float(row[f"i_{p}_ka"]) for p in "abc"}
        branches[element.id].update({f"i_{p}_from_ka": float(row[f"i_{p}_from_ka"]) for p in "abc"})
        neutral[element.id] = float(row["i_n_ka"])
    for element in grid.transformers:
        if element.id not in ids.forward:
            continue
        idx = ids.pp_ref(element.id)
        if hasattr(net, "res_trafo_3ph") and idx in net.res_trafo_3ph.index:
            row = net.res_trafo_3ph.loc[idx]
            branches[element.id] = {f"i_{p}_ka": float(row[f"i_{p}_ka"]) for p in "abc" if f"i_{p}_ka" in row}
    return {"study": "unbalanced_lf", "converged": bool(net.converged), "solver": "pandapower runpp_3ph", "solver_version": pp.__version__, "buses": buses, "branch_currents": branches, "neutral_currents_ka": neutral, "neutral_current_available": bool(neutral), "messages": [] if neutral else ["Neutral current is unavailable for the returned branch types."]}
