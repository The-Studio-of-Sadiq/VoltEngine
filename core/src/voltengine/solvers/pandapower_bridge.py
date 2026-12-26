"""Translate the VoltGrid v1.0/v1.1 model to pandapower's electrical tables."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Literal

import pandapower as pp
import pandas as pd

from voltengine.cgm.models import Motor, VoltGrid
from voltengine.solvers.bus_fusion import fuse_buses, open_branches

# For the peak current pandapower scales reactances to 20 Hz, but not at a bus without
# any conductance. A source entered with R = 0 therefore gets this tiny R/X.
_MIN_SC_RX = 1e-6
# Sources on one busbar whose R/X differ by no more than this stay on one node. The peak
# current is then at most 0.005 % off.
_RX_TOLERANCE = 0.01


@dataclass
class IdMap:
    """Stable mapping between VoltGrid identifiers and pandapower table rows."""

    forward: dict[str, tuple[str, int]] = field(default_factory=dict)
    reverse: dict[tuple[str, int], str] = field(default_factory=dict)

    def add(self, ident: str, table: str, index: int) -> None:
        ref = (table, int(index))
        self.forward[ident] = ref
        self.reverse[ref] = ident

    def pp_ref(self, ident: str) -> int:
        return self.forward[ident][1]

    def volt_ref(self, table: str, index: int) -> str | None:
        return self.reverse.get((table, int(index)))


def _parse_bool_tag(raw: str) -> bool:
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _iec_motor_rx(motor: Motor, vn_kv: float) -> float:
    """Return motor R/X ratio using IEC 60909-0 §3.8.2 defaults when unset."""
    if motor.rx is not None:
        return float(motor.rx)
    if vn_kv <= 1.0:
        return 0.42
    pole_pairs = (motor.poles // 2) if motor.poles else 2
    mw_per_pole_pair = motor.pn_mech_mw / pole_pairs
    return 0.10 if mw_per_pole_pair >= 1.0 else 0.15


def _sync_motor_mva(motor) -> float:
    return motor.pn_mech_mw / (motor.efficiency_percent / 100.0) / motor.cos_phi


def iec_sync_motor_rx(motor, vn_kv: float) -> float:
    """Fictitious R/X''d of a synchronous machine for the peak current (IEC 60909-0)."""
    if vn_kv <= 1.0:
        return 0.15
    return 0.05 if _sync_motor_mva(motor) >= 100.0 else 0.07


def _create_iec_sync_motor(net, motor, bus: int, vn_kv: float, vn_bus_kv: float, lv_tol_percent: int) -> int:
    """Synchronous motor with the impedance K_G * (R + jX''d) of a synchronous generator.

    It is a pandapower ``motor`` and not a ``gen``: pandapower keeps one K_G per bus,
    and for the peak current the machines of a bus replace the grid infeed and the
    induction motors there. Without X''d the impedance is NaN; the study then refuses.
    """
    c_max = 1.05 if vn_bus_kv < 1.0 and lv_tol_percent == 6 else 1.1
    typical = iec_sync_motor_rx(motor, vn_kv)
    rx = max(typical if motor.rx is None else min(motor.rx, typical), _MIN_SC_RX)
    x = math.nan if motor.xdss_pu is None else motor.xdss_pu
    k_g = vn_bus_kv / vn_kv * c_max / (1.0 + x * math.sqrt(1.0 - motor.cos_phi**2))
    return pp.create_motor(
        net,
        bus=bus,
        pn_mech_mw=_sync_motor_mva(motor),  # with efficiency and power factor 1: the rated MVA
        cos_phi=1.0,
        cos_phi_n=1.0,
        efficiency_percent=100.0,
        efficiency_n_percent=100.0,
        lrc_pu=1.0 / (k_g * x * math.hypot(1.0, rx)),
        rx=rx,
        vn_kv=vn_kv,
        name=motor.name,
        in_service=motor.in_service,
    )


def connected_unit_transformers(grid: VoltGrid) -> set[str]:
    """Two-winding transformers that can make a power station unit: in service at both ends.

    pandapower fails on a generator whose unit transformer is out of the network. Such a
    generator is no unit, so it gets the K_G of a generator without a unit transformer.
    """
    buses = {bus.id for bus in grid.buses if bus.in_service}
    opened = open_branches(grid)
    return {
        t.id
        for t in grid.transformers
        if t.in_service and ("transformer", t.id) not in opened and {t.hv_bus, t.lv_bus} <= buses
    }


def to_pandapower(
    grid: VoltGrid,
    mode: Literal["load_flow", "short_circuit"] = "load_flow",
    lv_tol_percent: int = 10,
):
    """Build an equivalent pandapower network, preserving equipment parameters.

    ``mode`` controls synchronous ``Motor`` mapping: ``"load_flow"`` models a
    synchronous motor as a constant-PQ load (lagging, absorbing reactive power)
    at its operating point, while ``"short_circuit"`` models it as a
    pandapower ``motor`` with impedance ``K_G * (R + jX''d)`` (overexcited
    K_G convention). All synchronous motors are treated as regulated, which
    gives the higher Ik'' and ip. Leaving them out of the minimum case is our
    choice for the lower current, not a quoted rule.
    """
    net = pp.create_empty_network(f_hz=grid.frequency_hz, sn_mva=grid.sn_mva)
    ids = IdMap()
    bus_vn = {bus.id: bus.vn_kv for bus in grid.buses}

    def record(ident: str, table: str, index: int) -> int:
        ids.add(ident, table, index)
        return index

    for bus in grid.buses:
        index = pp.create_bus(
            net, vn_kv=bus.vn_kv, name=bus.name, in_service=bus.in_service
        )
        record(bus.id, "bus", index)

    for source in grid.external_grids:
        rx_max = source.rx_max
        rx_min = source.rx_min
        if mode == "short_circuit":
            if rx_max is not None:
                rx_max = max(float(rx_max), _MIN_SC_RX)
            if rx_min is not None:
                rx_min = max(float(rx_min), _MIN_SC_RX)
        index = pp.create_ext_grid(
            net,
            bus=ids.pp_ref(source.bus),
            vm_pu=source.vm_pu,
            va_degree=source.va_degree,
            name=source.name,
            in_service=source.in_service,
            s_sc_max_mva=source.s_sc_max_mva,
            s_sc_min_mva=source.s_sc_min_mva,
            rx_max=rx_max,
            rx_min=rx_min,
            x0x_max=source.x0x_max,
            r0x0_max=source.r0x0_max,
            # VoltGrid v1.0 stores one zero-sequence ratio pair. pandapower's
            # IEC 60909 minimum case also needs x0x_min/r0x0_min; reuse the
            # max-case ratios (standard practice when the utility gives a
            # single X0/X1, R0/X0), while S''k min still sets the magnitude.
            x0x_min=source.x0x_max,
            r0x0_min=source.r0x0_max,
        )
        record(source.id, "ext_grid", index)

    for line in grid.lines:
        params = dict(
            net=net,
            from_bus=ids.pp_ref(line.from_bus),
            to_bus=ids.pp_ref(line.to_bus),
            length_km=line.length_km,
            r_ohm_per_km=line.r_ohm_per_km,
            x_ohm_per_km=line.x_ohm_per_km,
            c_nf_per_km=line.c_nf_per_km,
            max_i_ka=line.max_i_ka,
            name=line.name,
            in_service=line.in_service,
            parallel=line.parallel,
        )
        for field_name in (
            "r0_ohm_per_km",
            "x0_ohm_per_km",
            "c0_nf_per_km",
            "endtemp_degree",
        ):
            value = getattr(line, field_name)
            if value is not None:
                params[field_name] = value
        index = pp.create_line_from_parameters(**params)
        record(line.id, "line", index)

    in_service_buses = {bus.id for bus in grid.buses if bus.in_service}
    unit_trafos = connected_unit_transformers(grid)
    # K_S of the unit already corrects these transformers, so pandapower must not apply K_T too.
    ps_unit_trafos = (
        {
            gen.tags["power_station_trafo"]
            for gen in grid.generators
            if gen.in_service
            and gen.bus in in_service_buses
            and gen.tags.get("power_station_trafo") in unit_trafos
        }
        if mode == "short_circuit"
        else set()
    )

    for trafo in grid.transformers:
        params = dict(
            net=net,
            hv_bus=ids.pp_ref(trafo.hv_bus),
            lv_bus=ids.pp_ref(trafo.lv_bus),
            sn_mva=trafo.sn_mva,
            vn_hv_kv=trafo.vn_hv_kv,
            vn_lv_kv=trafo.vn_lv_kv,
            vkr_percent=trafo.vkr_percent,
            vk_percent=trafo.vk_percent,
            pfe_kw=trafo.pfe_kw,
            i0_percent=trafo.i0_percent,
            shift_degree=trafo.shift_degree,
            tap_side=trafo.tap_side,
            tap_neutral=trafo.tap_neutral,
            tap_min=trafo.tap_min,
            tap_max=trafo.tap_max,
            tap_pos=trafo.tap_pos,
            tap_step_percent=trafo.tap_step_percent,
            tap_changer_type="Ratio" if trafo.tap_step_percent > 0 else None,
            name=trafo.name,
            in_service=trafo.in_service,
            parallel=trafo.parallel,
            vector_group=trafo.vector_group,
        )
        if trafo.vk0_percent is not None:
            params["vk0_percent"] = trafo.vk0_percent
        if trafo.vkr0_percent is not None:
            params["vkr0_percent"] = trafo.vkr0_percent
        if trafo.vk0_percent is not None:
            # pandapower IEC 60909 zero-sequence transformer modelling needs the
            # magnetizing data and the zero-sequence HV partition in addition to
            # vk0/vkr0. The CGM carries none of them, so apply pandapower's
            # documented defaults (mag0_percent=100, mag0_rx=0, si0_hv_partial=0.9).
            # Zero-sequence calculation also requires the vector group without the
            # clock-number phase shift; the shift is carried in shift_degree.
            params["mag0_percent"] = 100.0
            params["mag0_rx"] = 0.0
            params["si0_hv_partial"] = 0.9
            params["vector_group"] = trafo.vector_group.rstrip("0123456789") or trafo.vector_group
        if "power_station_unit" in trafo.tags:
            params["power_station_unit"] = _parse_bool_tag(trafo.tags["power_station_unit"])
        if trafo.id in ps_unit_trafos:
            params["power_station_unit"] = True
        if "oltc" in trafo.tags:
            params["oltc"] = _parse_bool_tag(trafo.tags["oltc"])
        if "pt_percent" in trafo.tags:
            params["pt_percent"] = float(trafo.tags["pt_percent"])
        for tag_name in ("xn_ohm", "mag0_percent", "mag0_rx", "si0_hv_partial"):
            if tag_name in trafo.tags:
                params[tag_name] = float(trafo.tags[tag_name])
        index = pp.create_transformer_from_parameters(**params)
        record(trafo.id, "trafo", index)

    for t3 in grid.transformers3w:
        params = dict(
            net=net,
            hv_bus=ids.pp_ref(t3.hv_bus),
            mv_bus=ids.pp_ref(t3.mv_bus),
            lv_bus=ids.pp_ref(t3.lv_bus),
            vn_hv_kv=t3.vn_hv_kv,
            vn_mv_kv=t3.vn_mv_kv,
            vn_lv_kv=t3.vn_lv_kv,
            sn_hv_mva=t3.sn_hv_mva,
            sn_mv_mva=t3.sn_mv_mva,
            sn_lv_mva=t3.sn_lv_mva,
            vk_hv_percent=t3.vk_hv_percent,
            vk_mv_percent=t3.vk_mv_percent,
            vk_lv_percent=t3.vk_lv_percent,
            vkr_hv_percent=t3.vkr_hv_percent,
            vkr_mv_percent=t3.vkr_mv_percent,
            vkr_lv_percent=t3.vkr_lv_percent,
            pfe_kw=t3.pfe_kw,
            i0_percent=t3.i0_percent,
            shift_mv_degree=t3.shift_mv_degree,
            shift_lv_degree=t3.shift_lv_degree,
            tap_side=t3.tap_side,
            tap_neutral=t3.tap_neutral,
            tap_min=t3.tap_min,
            tap_max=t3.tap_max,
            tap_pos=t3.tap_pos,
            tap_step_percent=t3.tap_step_percent,
            tap_changer_type="Ratio" if t3.tap_step_percent > 0 else None,
            name=t3.name,
            in_service=t3.in_service,
            vector_group=t3.vector_group,
        )
        has_zero_seq = (
            t3.vk0_hv_percent is not None
            and t3.vk0_mv_percent is not None
            and t3.vk0_lv_percent is not None
            and t3.vkr0_hv_percent is not None
            and t3.vkr0_mv_percent is not None
            and t3.vkr0_lv_percent is not None
        )
        if t3.vk0_hv_percent is not None:
            params["vk0_hv_percent"] = t3.vk0_hv_percent
        if t3.vk0_mv_percent is not None:
            params["vk0_mv_percent"] = t3.vk0_mv_percent
        if t3.vk0_lv_percent is not None:
            params["vk0_lv_percent"] = t3.vk0_lv_percent
        if t3.vkr0_hv_percent is not None:
            params["vkr0_hv_percent"] = t3.vkr0_hv_percent
        if t3.vkr0_mv_percent is not None:
            params["vkr0_mv_percent"] = t3.vkr0_mv_percent
        if t3.vkr0_lv_percent is not None:
            params["vkr0_lv_percent"] = t3.vkr0_lv_percent
        if has_zero_seq:
            vg_clean = re.sub(r"\d+", "", t3.vector_group or "")
            if vg_clean:
                params["vector_group"] = vg_clean
        index = pp.create_transformer3w_from_parameters(**params)
        record(t3.id, "trafo3w", index)

    for load in grid.loads:
        per_phase = (
            load.p_a_mw,
            load.p_b_mw,
            load.p_c_mw,
            load.q_a_mvar,
            load.q_b_mvar,
            load.q_c_mvar,
        )
        if any(v is not None for v in per_phase):
            p_mw = (load.p_a_mw or 0.0) + (load.p_b_mw or 0.0) + (load.p_c_mw or 0.0)
            q_mvar = (load.q_a_mvar or 0.0) + (load.q_b_mvar or 0.0) + (load.q_c_mvar or 0.0)
        else:
            p_mw = load.p_mw
            q_mvar = load.q_mvar
        index = pp.create_load(
            net,
            bus=ids.pp_ref(load.bus),
            p_mw=p_mw,
            q_mvar=q_mvar,
            scaling=load.scaling,
            name=load.name,
            in_service=load.in_service,
        )
        record(load.id, "load", index)

    for generator in grid.static_generators:
        index = pp.create_sgen(
            net,
            bus=ids.pp_ref(generator.bus),
            p_mw=generator.p_mw,
            q_mvar=generator.q_mvar,
            name=generator.name,
            in_service=generator.in_service,
            sn_mva=generator.sn_mva,
            k=generator.k_sc,
            generator_type="current_source",
            scaling=generator.scaling,
        )
        record(generator.id, "sgen", index)

    for generator in grid.generators:
        gen_kwargs = {}
        if generator.tags.get("power_station_trafo") in unit_trafos:
            gen_kwargs["power_station_trafo"] = ids.pp_ref(generator.tags["power_station_trafo"])
        if "pg_percent" in generator.tags:
            gen_kwargs["pg_percent"] = float(generator.tags["pg_percent"])
        vn_kv = float(generator.vn_kv) if generator.vn_kv is not None else bus_vn[generator.bus]
        rdss_ohm = generator.rdss_ohm
        if rdss_ohm is None and generator.xdss_pu is not None:
            xdss_ohm = float(generator.xdss_pu) * (vn_kv ** 2) / float(generator.sn_mva)
            if vn_kv <= 1.0:
                k = 0.15
            elif generator.sn_mva < 100.0:
                k = 0.07
            else:
                k = 0.05
            rdss_ohm = k * xdss_ohm
        if mode == "short_circuit" and generator.xdss_pu is not None:
            xdss_ohm = float(generator.xdss_pu) * (vn_kv ** 2) / float(generator.sn_mva)
            rdss_ohm = max(float(rdss_ohm), _MIN_SC_RX * xdss_ohm)
        index = pp.create_gen(
            net,
            bus=ids.pp_ref(generator.bus),
            p_mw=generator.p_mw,
            vm_pu=generator.vm_pu,
            sn_mva=generator.sn_mva,
            min_q_mvar=generator.min_q_mvar,
            max_q_mvar=generator.max_q_mvar,
            name=generator.name,
            in_service=generator.in_service,
            slack=generator.slack,
            vn_kv=vn_kv,
            xdss_pu=generator.xdss_pu,
            rdss_ohm=rdss_ohm,
            cos_phi=generator.cos_phi,
            **gen_kwargs,
        )
        record(generator.id, "gen", index)

    for motor in grid.motors:
        vn_kv = float(motor.vn_kv) if motor.vn_kv is not None else bus_vn[motor.bus]
        if motor.kind == "induction":
            rx = _iec_motor_rx(motor, vn_kv)
            if mode == "short_circuit":
                rx = max(rx, _MIN_SC_RX)
            index = pp.create_motor(
                net,
                bus=ids.pp_ref(motor.bus),
                pn_mech_mw=motor.pn_mech_mw,
                cos_phi=motor.cos_phi,
                efficiency_percent=motor.efficiency_percent,
                loading_percent=motor.loading_percent,
                lrc_pu=motor.lrc_pu,
                scaling=1.0,
                vn_kv=vn_kv,
                rx=rx,
                cos_phi_n=motor.cos_phi,
                efficiency_n_percent=motor.efficiency_percent,
                name=motor.name,
                in_service=motor.in_service,
            )
            record(motor.id, "motor", index)
        else:
            if mode == "load_flow":
                p_el_mw, q_el_mvar = motor.electrical_power()
                index = pp.create_load(
                    net,
                    bus=ids.pp_ref(motor.bus),
                    p_mw=p_el_mw,
                    q_mvar=q_el_mvar,
                    scaling=1.0,
                    name=motor.name,
                    in_service=motor.in_service,
                )
                record(motor.id, "load", index)
            else:
                record(motor.id, "motor", _create_iec_sync_motor(
                    net, motor, ids.pp_ref(motor.bus), vn_kv, bus_vn[motor.bus], lv_tol_percent
                ))

    for storage in grid.storages:
        index = pp.create_storage(
            net,
            bus=ids.pp_ref(storage.bus),
            p_mw=storage.p_mw,
            max_e_mwh=storage.max_e_mwh,
            soc_percent=storage.soc_percent,
            sn_mva=storage.sn_mva,
            name=storage.name,
            in_service=storage.in_service,
        )
        record(storage.id, "storage", index)

    for shunt in grid.shunts:
        index = pp.create_shunt(
            net,
            bus=ids.pp_ref(shunt.bus),
            q_mvar=shunt.q_mvar,
            p_mw=shunt.p_mw,
            vn_kv=shunt.vn_kv,
            name=shunt.name,
            in_service=shunt.in_service,
        )
        record(shunt.id, "shunt", index)

    element_type = {"line": "l", "transformer": "t", "transformer3w": "t3", "bus": "b"}
    for switch in grid.switches:
        closed = switch.closed and switch.in_service if switch.element_type == "bus" else switch.closed
        index = pp.create_switch(
            net,
            bus=ids.pp_ref(switch.bus),
            element=ids.pp_ref(switch.element),
            et=element_type[switch.element_type],
            closed=closed,
            type=switch.kind,
            name=switch.name,
        )
        record(switch.id, "switch", index)

    if mode == "short_circuit":
        _separate_sources(net, grid, ids)

    return net, ids


def _move_to_own_bus(net, members: list[tuple[str, int, float]]) -> None:
    """Move sources to a new node that hangs on their busbar by a millionth of their impedance."""
    first_table, first_idx, _ = members[0]
    old_bus = int(net[first_table].at[first_idx, "bus"])
    new_bus = pp.create_bus(net, vn_kv=float(net.bus.at[old_bus, "vn_kv"]))
    for table, idx, _ in members:
        net[table].at[idx, "bus"] = new_bus
    pp.create_impedance(
        net,
        from_bus=old_bus,
        to_bus=new_bus,
        rft_pu=0.0,
        xft_pu=1e-7,
        rft0_pu=0.0,
        xft0_pu=1e-7,
        gf0_pu=0.0,
        bf0_pu=0.0,
        sn_mva=sum(sn for _, _, sn in members),
    )


def _source_rx(net, table: str, idx: int) -> tuple[float, float] | None:
    """R/X of an external grid or motor in the maximum and minimum case, or None without a value."""
    if table == "ext_grid":
        rx_max = net.ext_grid.at[idx, "rx_max"] if "rx_max" in net.ext_grid.columns else math.nan
        rx_min = net.ext_grid.at[idx, "rx_min"] if "rx_min" in net.ext_grid.columns else math.nan
        if pd.isna(rx_min):
            rx_min = rx_max
        if pd.isna(rx_max):
            rx_max = rx_min
        if pd.isna(rx_max) or pd.isna(rx_min):
            return None
        return float(rx_max), float(rx_min)
    rx = net.motor.at[idx, "rx"] if "rx" in net.motor.columns else math.nan
    if pd.isna(rx):
        return None
    return float(rx), float(rx)


def _separate_sources(net, grid: VoltGrid, ids: IdMap) -> None:
    """Give sources that share a busbar nodes of their own where pandapower would mix them.

    With a generator on the busbar: pandapower keeps one K_G per bus (the last generator
    wins), and for the peak current the R/X of the generators replaces the grid infeed and
    motors there. So each source gets a node, except the power station generators, or
    without those the first grid infeed.

    Without a generator: pandapower adds the sources up before it scales the reactances to
    20 Hz, which gives too low a peak current when their R/X differ. So the sources are
    grouped by R/X; the first group stays and each further group gets one shared node.
    """
    bus_map = fuse_buses(grid).bus_map
    in_service_buses = {bus.id for bus in grid.buses if bus.in_service}
    per_fused: dict[str, list[tuple[str, int, float]]] = {}

    for source in grid.external_grids:
        if source.in_service and source.bus in in_service_buses:
            sn = source.s_sc_max_mva or source.s_sc_min_mva or 1000.0
            per_fused.setdefault(bus_map[source.bus], []).append(
                ("ext_grid", ids.pp_ref(source.id), float(sn))
            )
    for gen in grid.generators:
        if gen.in_service and gen.bus in in_service_buses:
            per_fused.setdefault(bus_map[gen.bus], []).append(
                ("gen", ids.pp_ref(gen.id), float(gen.sn_mva))
            )
    for motor in grid.motors:
        if motor.in_service and motor.bus in in_service_buses:
            per_fused.setdefault(bus_map[motor.bus], []).append(
                ("motor", ids.pp_ref(motor.id), _sync_motor_mva(motor))
            )

    has_ps_col = "power_station_trafo" in net.gen.columns
    for sources in per_fused.values():
        if len(sources) <= 1:
            continue
        if any(table == "gen" for table, _, _ in sources):
            has_ps = has_ps_col and any(
                table == "gen" and pd.notna(net.gen.at[idx, "power_station_trafo"])
                for table, idx, _ in sources
            )
            grid_kept = False
            for table, idx, sn_mva in sources:
                if has_ps:
                    # pandapower looks up the unit transformer through the bus of the ps generator.
                    if table == "gen" and pd.notna(net.gen.at[idx, "power_station_trafo"]):
                        continue
                elif table == "ext_grid" and not grid_kept:
                    grid_kept = True  # a second grid infeed can have another R/X
                    continue
                _move_to_own_bus(net, [(table, idx, sn_mva)])
            continue

        groups: list[tuple[tuple[float, float] | None, list[tuple[str, int, float]]]] = []
        for item in sources:
            rx = _source_rx(net, item[0], item[1])
            for rep, members in groups:
                if (
                    rep is not None
                    and rx is not None
                    and abs(rx[0] - rep[0]) <= _RX_TOLERANCE
                    and abs(rx[1] - rep[1]) <= _RX_TOLERANCE
                ):
                    members.append(item)
                    break
            else:
                groups.append((rx, [item]))
        for _, members in groups[1:]:
            _move_to_own_bus(net, members)
