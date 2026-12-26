"""Three-phase unbalanced load flow via pandapower runpp_3ph.

Loads with per-phase values (p_a_mw ...) or a phase subset (phases "a", "ab" ...)
become pandapower asymmetric loads; ``connection == "delta"`` uses pandapower's
delta type, where the a/b/c values are the ab/bc/ca branches. Other injections
stay balanced; static generators and storages are loads here, because
runpp_3ph leaves pandapower's own tables for them out. Needs zero-sequence data (external grid x0x/r0x0, line r0/x0/c0,
transformer vector group and vk0); missing data is reported, not guessed.
Results: phase voltages, VUF = |V2|/|V1| (IEC 61000-2-12 style) and LVUR
(NEMA MG 1: max deviation from the average phase voltage / average).
"""
import math
import re

import numpy as np
import pandapower as pp

from voltengine.cgm.models import VoltGrid
from voltengine.solvers.bus_fusion import name_some, open_branches, reachable_buses, supply_buses
from voltengine.solvers.opendss_lf import _with_neutral_path
from voltengine.solvers.pandapower_bridge import to_pandapower

# Largest zero-sequence voltage (pu) that counts as none.
_NO_V0 = 1e-5


def _refused(message: str, *more: str) -> dict:
    return {
        "study": "unbalanced_lf",
        "converged": False,
        "solver": "pandapower runpp_3ph",
        "solver_version": pp.__version__,
        "buses": {},
        "branch_currents": {},
        "neutral_currents_ka": {},
        "neutral_current_available": False,
        "messages": [message, *more],
    }


def _group(trafo) -> str:
    return re.sub(r"[\d\s]", "", trafo.vector_group).lower()


def _names(units) -> str:
    return ", ".join(f"{t.name or t.id} ({t.vector_group})" for t in units)


def _no_neutral_message(units) -> str:
    return (
        "The three-phase load flow cannot model these transformers together with an unbalanced "
        f"network or with load behind them: {_names(units)}. Their windings pass no neutral current. "
        "It can model Dyn, YNyn and Yzn; the OpenDSS study can model balanced load behind them."
    )


def _assumed_group_messages(units) -> list[str]:
    assumed = [t for t in units if t.tags.get("vector_group_assumed") == t.vector_group]
    if not assumed:
        return []
    names = ", ".join(t.name or t.id for t in assumed)
    return [
        "The imported file gives no vector group for these transformers, so one that fits "
        f"their phase shift was assumed. The real one can change this result. Enter it in the transformer editor: {names}."
    ]


def run_unbalanced_load_flow(grid: VoltGrid, vuf_limit_percent: float = 2.0) -> dict:
    gens = [g for g in grid.generators if g.in_service]
    if gens:
        return _refused(
            f"Three-phase load flow cannot model voltage-controlled generators: "
            f"{name_some(grid, (g.id for g in gens))}."
        )

    refused = [
        t
        for t in grid.transformers
        if t.in_service and _group(t) not in ("ynyn", "dyn", "yzn", "yy", "yd", "dy", "dd")
    ]
    if refused:
        return _refused(
            "The three-phase load flow cannot model the vector group of these transformers: "
            f"{_names(refused)}. It can model Dyn, YNyn and Yzn. In a star-star unit with one "
            "neutral, such as Yyn0, the neutral current magnetises the core, and the network data "
            "has no value for that."
        )

    supplied = reachable_buses(grid, supply_buses(grid))
    opened = open_branches(grid)
    in_use = [
        t for t in grid.transformers if t.in_service and t.hv_bus in supplied and ("transformer", t.id) not in opened
    ]
    # Behind these units the star point floats: only positive and negative sequence reach it.
    floating = supplied - _with_neutral_path(grid, supply_buses(grid))
    floating_units = [
        t for t in in_use if _group(t) in ("yy", "yd", "dy", "dd") and {t.hv_bus, t.lv_bus} & floating
    ]

    net, ids = to_pandapower(grid, mode="load_flow")
    net.trafo = net.trafo[net.trafo.in_service]  # runpp_3ph reads the vector group of spare units too
    net.switch = net.switch[(net.switch.et != "t") | net.switch.element.isin(net.trafo.index)]
    if "mag0_percent" in net.trafo:
        # Without a measured value, no zero-sequence current is lost in the core.
        measured = [ids.pp_ref(t.id) for t in grid.transformers if "mag0_percent" in t.tags]
        assumed = net.trafo.mag0_percent.notna() & ~net.trafo.index.isin(measured)
        net.trafo.loc[assumed, "mag0_percent"] = 1e6
        # A zigzag phase is the difference of two legs, so towards the grid it acts like Dyn.
        net.trafo.loc[net.trafo.vector_group.str.lower() == "yzn", "vector_group"] = "Dyn"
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
    for motor in grid.motors:
        if motor.kind == "induction":
            p_mw, q_mvar = motor.electrical_power()
            pp.create_load(
                net,
                bus=ids.pp_ref(motor.bus),
                p_mw=p_mw,
                q_mvar=q_mvar,
                scaling=1.0,
                name=motor.name,
                in_service=motor.in_service,
            )
    injections = [(sg, -sg.p_mw * sg.scaling, -sg.q_mvar * sg.scaling) for sg in grid.static_generators]
    injections += [(st, st.p_mw, 0.0) for st in grid.storages]
    for element, p_mw, q_mvar in injections:
        if element.in_service and element.id in ids.forward:
            table, idx = ids.forward[element.id]
            net[table].at[idx, "in_service"] = False
            pp.create_load(net, bus=ids.pp_ref(element.bus), p_mw=p_mw, q_mvar=q_mvar, scaling=1.0, name=element.name)
    try:
        pp.runpp_3ph(net, calculate_voltage_angles=True)
    except Exception as exc:  # pandapower raises KeyError/LoadflowNotConverged/... on bad 3ph data
        if floating_units and isinstance(exc, pp.LoadflowNotConverged):
            return _refused(_no_neutral_message(floating_units), *_assumed_group_messages(in_use))
        return {"study": "unbalanced_lf", "converged": False, "solver": "pandapower runpp_3ph",
                "solver_version": pp.__version__, "buses": {}, "branch_currents": {}, "neutral_currents_ka": {},
                "neutral_current_available": False,
                "messages": [f"Three-phase load flow failed ({type(exc).__name__}: {exc}). Check zero-sequence data: "
                             "external grid x0x_max/r0x0_max, line r0/x0/c0 per km, transformer vector group and vk0."]}
    bad_buses: list[str] = []
    with_v0: set[str] = set()  # buses with a zero-sequence voltage
    buses = {}
    for bus in grid.buses:
        i = ids.pp_ref(bus.id)
        abc = [(float(net.res_bus_3ph.at[i, f"vm_{p}_pu"]), float(net.res_bus_3ph.at[i, f"va_{p}_degree"])) for p in "abc"]
        if bus.in_service and bus.id in supplied:
            if any(not math.isfinite(m) or not math.isfinite(a) or m > 2.0 for m, a in abc):
                bad_buses.append(bus.id)
        v = np.array([m*np.exp(1j*np.deg2rad(a)) for m, a in abc]); alpha = np.exp(2j*np.pi/3)
        if bus.id in supplied and not abs(v.sum()/3) <= _NO_V0:
            with_v0.add(bus.id)
        v1 = (v[0] + alpha*v[1] + alpha**2*v[2])/3
        v2 = (v[0] + alpha**2*v[1] + alpha*v[2])/3
        vuf = 100*abs(v2)/abs(v1) if abs(v1) else None
        lvur = 100*(max(x[0] for x in abc)-min(x[0] for x in abc))/np.mean([x[0] for x in abc])
        buses[bus.id] = {**{f"vm_{p}_pu": abc[j][0] for j,p in enumerate("abc")}, **{f"va_{p}_degree": abc[j][1] for j,p in enumerate("abc")}, "vuf_percent": vuf, "lvur_percent": float(lvur), "vuf_limit_percent": vuf_limit_percent, "vuf_exceeds_limit": vuf is not None and vuf > vuf_limit_percent}
    wrong = [t for t in floating_units if {t.hv_bus, t.lv_bus} & floating & with_v0]
    if wrong:
        return _refused(_no_neutral_message(wrong), *_assumed_group_messages(in_use))
    # pandapower turns the zero sequence by the phase shift too, which is right for 0 and 180 degrees only.
    turned = [
        t for t in in_use
        if _group(t) == "ynyn" and abs((t.shift_degree + 90.0) % 180.0 - 90.0) > 0.5 and {t.hv_bus, t.lv_bus} & with_v0
    ]
    if turned and not bad_buses:
        return _refused(
            "The three-phase load flow cannot model an unbalanced network with these transformers, because "
            "both neutrals are earthed and the phase shift is not 0 or 180 degrees: "
            + ", ".join(f"{t.name or t.id} ({t.vector_group}, {t.shift_degree:g} degrees)" for t in turned)
            + ". The OpenDSS study can model them."
        )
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
    messages: list[str] = []
    if bad_buses:
        messages.append(f"Three-phase load flow gave non-finite or out-of-range voltages at: {name_some(grid, bad_buses)}.")
    if not neutral:
        messages.append("Neutral current is unavailable for the returned branch types.")
    messages += _assumed_group_messages(in_use)
    return {"study": "unbalanced_lf", "converged": bool(net.converged) and not bad_buses, "solver": "pandapower runpp_3ph", "solver_version": pp.__version__, "buses": buses, "branch_currents": branches, "neutral_currents_ka": neutral, "neutral_current_available": bool(neutral), "messages": messages}
