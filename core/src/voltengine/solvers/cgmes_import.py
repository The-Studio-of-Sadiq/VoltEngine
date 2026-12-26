"""Import CGMES CIM EQ-style XML into the canonical VoltGrid v1.0 model."""

from __future__ import annotations

import math

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from voltengine.cgm.models import (
    Bus,
    ExternalGrid,
    Generator,
    Line,
    Load,
    Shunt,
    Transformer2W,
    Transformer3W,
    Motor,
    VoltGrid,
)
from voltengine.solvers.import_pandapower import _vector_group, _vector_group_3w
from voltengine.solvers.raw_import import _assumed_group_warning

_SYSTEM_BASE_MVA = 100.0
_FREQUENCY_HZ = 50.0
_CIM_KINDS = {
    "d": "D",
    "y": "Y",
    "z": "Z",
    "yn": "Yn",
    "zn": "Zn",
    "a": "A",
}


def _end_connection_kind(elem: ET.Element) -> str | None:
    raw = None
    for c in elem:
        if _localname(c.tag).endswith("connectionKind"):
            raw = _ref(c) or _text(c)
            break
    if raw is None:
        for k, v in elem.attrib.items():
            if _localname(k).endswith("connectionKind"):
                raw = v
                break
    if not raw:
        return None
    token = raw.strip().split("#")[-1].split(".")[-1].strip().lower()
    return _CIM_KINDS.get(token)


def _end_grounded(elem: ET.Element) -> bool | None:
    raw = None
    for c in elem:
        ln = _localname(c.tag)
        if ln == "grounded" or ln.endswith(".grounded"):
            raw = _text(c)
            break
    if raw is None:
        for k, v in elem.attrib.items():
            lk = _localname(k)
            if lk == "grounded" or lk.endswith(".grounded"):
                raw = v
                break
    if not raw:
        return None
    val = raw.strip().lower()
    if val == "false":
        return False
    if val == "true":
        return True
    return None


def _end_phase_angle_clock(elem: ET.Element) -> int | None:
    raw = None
    for c in elem:
        if _localname(c.tag).endswith("phaseAngleClock"):
            raw = _text(c)
            break
    if raw is None:
        for k, v in elem.attrib.items():
            if _localname(k).endswith("phaseAngleClock"):
                raw = v
                break
    if not raw:
        return None
    try:
        clock = int(raw.strip())
    except ValueError:
        return None
    return clock if 0 <= clock <= 11 else None


def _localname(tag: str) -> str:
    return tag.split("}")[-1].split(":")[-1] if "}" in tag or ":" in tag else tag


def _sanitize_id(token: str, fallback: str = "element") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.:-]+", "-", token.strip()).strip("-")
    return cleaned or fallback


def _unique_id(base: str, used: set[str]) -> str:
    candidate = _sanitize_id(base, "element")
    if candidate not in used:
        used.add(candidate)
        return candidate
    suffix = 2
    while f"{candidate}-{suffix}" in used:
        suffix += 1
    unique = f"{candidate}-{suffix}"
    used.add(unique)
    return unique


def _attr(elem: ET.Element, name: str) -> str | None:
    for k, v in elem.attrib.items():
        if _localname(k) == name:
            return v
    return None


def _ref(elem: ET.Element) -> str | None:
    # rdf:resource / rdf:ID / rdf:about
    for k, v in elem.attrib.items():
        lk = _localname(k)
        if lk in ("resource", "about", "ID", "id"):
            return v
    return None


def _text(elem: ET.Element | None) -> str:
    if elem is None:
        return ""
    return (elem.text or "").strip()


def _float(text: str, default: float = 0.0) -> float:
    try:
        return float(text)
    except (ValueError, TypeError):
        return default


class _Ctx:
    def __init__(self, root: ET.Element):
        self.root = root
        self.by_id: dict[str, ET.Element] = {}
        self.all: list[ET.Element] = []
        for e in root.iter():
            self.all.append(e)
            rid = None
            for k, v in e.attrib.items():
                if _localname(k) in ("ID", "id", "about"):
                    rid = v
            if rid:
                self.by_id[rid.lstrip("#")] = e
                self.by_id[rid] = e

    def find_by_local(self, name: str) -> list[ET.Element]:
        return [e for e in self.all if _localname(e.tag) == name]

    def get(self, ref: str | None) -> ET.Element | None:
        if not ref:
            return None
        return self.by_id.get(ref.lstrip("#"))


def _name(elem: ET.Element) -> str:
    for child in elem:
        if _localname(child.tag) == "IdentifiedObject.name":
            return _text(child) or ""
    # sometimes name as attribute
    n = _attr(elem, "name")
    return n or ""


def _rated_u_kv(elem: ET.Element) -> float | None:
    v = _attr(elem, "ratedU")
    if v is None:
        # child element
        for c in elem:
            if _localname(c.tag) == "PowerTransformerEnd.ratedU":
                return _float(_text(c)) / 1000.0
    if v is not None:
        return _float(v) / 1000.0
    return None


def _kv(rated_u: float, bus_kv: float | None = None) -> float:
    """CIM ratedU in kV (CGMES), or in V in some exports.

    With the connected bus's nominal kV known, the reading closer to it wins;
    otherwise values above 1000 are taken as volts.
    """
    if rated_u <= 0:
        return bus_kv or 0.0
    if bus_kv:
        as_kv, as_v = rated_u, rated_u / 1000.0
        return as_kv if abs(math.log(as_kv / bus_kv)) <= abs(math.log(as_v / bus_kv)) else as_v
    return rated_u / 1000.0 if rated_u > 1000.0 else rated_u


def _mva(rated_s: float) -> float:
    """CIM ratedS: MVA in CGMES files (VA tolerated when above 1e4)."""
    return rated_s / 1e6 if rated_s > 1e4 else rated_s


def _pair_percent(ends: list[tuple[float, float, float]], s_pair_mva: float) -> tuple[float, float]:
    """(vk %, vkr %) on ``s_pair_mva`` from CIM end impedances (r ohm, x ohm, ratedU kV).

    Each PowerTransformerEnd carries its own star-branch impedance in ohms
    referred to its own ratedU; per-unit values on a common MVA base add.
    """
    r_pu = sum(r * s_pair_mva / (u * u) for r, _x, u in ends if u > 0)
    x_pu = sum(x * s_pair_mva / (u * u) for _r, x, u in ends if u > 0)
    return math.hypot(r_pu, x_pu) * 100.0, abs(r_pu) * 100.0


def parse_cgmes_text(text: str, grid_id: str = "imported-cgmes", name: str | None = None) -> tuple[VoltGrid, dict]:
    warnings: list[str] = []
    skipped: list[str] = []
    counts: dict[str, int] = {}
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise ValueError(f"Malformed CIM XML: {e}")

    ctx = _Ctx(root)

    # BaseVoltage map id -> nominal volts
    base_voltage_kv: dict[str, float] = {}
    for bv in ctx.find_by_local("BaseVoltage"):
        rid = None
        for k, v in bv.attrib.items():
            if _localname(k) in ("ID", "id", "about"):
                rid = v.lstrip("#")
        val = None
        for c in bv:
            if _localname(c.tag) == "BaseVoltage.nominalVoltage":
                val = _float(_text(c))
        if rid and val is not None:
            # CGMES nominalVoltage is in kV; values above 1000 are taken as volts.
            base_voltage_kv[rid] = val / 1000.0 if val > 1000.0 else val

    # VoltageLevel -> baseVoltage ref
    voltage_level_base: dict[str, str] = {}
    for vl in ctx.find_by_local("VoltageLevel"):
        rid = None
        for k, v in vl.attrib.items():
            if _localname(k) in ("ID", "id", "about"):
                rid = v.lstrip("#")
        bvref = None
        for c in vl:
            if _localname(c.tag) == "VoltageLevel.BaseVoltage":
                bvref = _ref(c)
            # also attribute style
        if rid:
            if bvref:
                voltage_level_base[rid] = bvref.lstrip("#")
            else:
                # maybe attribute baseVoltage
                a = _attr(vl, "baseVoltage")
                if a:
                    voltage_level_base[rid] = a.lstrip("#")

    # TopologicalNode / ConnectivityNode -> bus candidate
    # Map node id -> voltage kv
    node_kv: dict[str, float] = {}
    # TopologicalNode contained in VoltageLevel via VoltageLevel.TopologicalNodes or TopologicalNode.VoltageLevel? CIM has TopologicalNode.ConnectivityNodeContainer? Simpler: TopologicalNode has BaseVoltage? Actually TopologicalNode has no voltage; container VoltageLevel. We'll map via VoltageLevel.TopologicalNodes refs.
    for vl in ctx.find_by_local("VoltageLevel"):
        vlid = None
        for k, v in vl.attrib.items():
            if _localname(k) in ("ID", "id", "about"):
                vlid = v.lstrip("#")
        base_ref = voltage_level_base.get(vlid) if vlid else None
        kv = base_voltage_kv.get(base_ref) if base_ref else None
        # find refs to topological nodes
        for c in vl:
            if "TopologicalNode" in _localname(c.tag):
                r = _ref(c)
                if r and kv is not None:
                    node_kv[r.lstrip("#")] = kv
        # also attribute
    # ConnectivityNode -> TopologicalNode mapping via Terminal? We'll handle terminals later.
    # If TopologicalNode has VoltageLevel ref
    for tn in ctx.find_by_local("TopologicalNode"):
        tnid = None
        for k, v in tn.attrib.items():
            if _localname(k) in ("ID", "id", "about"):
                tnid = v.lstrip("#")
        # voltage level ref
        vlref = None
        bvref = None
        for c in tn:
            if _localname(c.tag) == "TopologicalNode.ConnectivityNodeContainer" or _localname(c.tag).endswith("VoltageLevel"):
                vlref = _ref(c)
            elif _localname(c.tag) == "TopologicalNode.BaseVoltage":
                bvref = _ref(c)
        if tnid and bvref and bvref.lstrip("#") in base_voltage_kv:
            node_kv[tnid] = base_voltage_kv[bvref.lstrip("#")]
        elif tnid and vlref:
            vlid = vlref.lstrip("#")
            base_ref = voltage_level_base.get(vlid)
            if base_ref and base_ref in base_voltage_kv:
                node_kv[tnid] = base_voltage_kv[base_ref]

    # Collect nodes (buses) from TopologicalNode and ConnectivityNode
    used_ids: set[str] = set()
    node_to_bus: dict[str, str] = {}  # equipment node ref -> bus id
    buses: list[Bus] = []

    def add_bus(node_id: str, kv: float | None = None) -> str:
        if node_id in node_to_bus:
            return node_to_bus[node_id]
        if kv is None:
            kv = node_kv.get(node_id)
        if kv is None:
            kv = 11.0
            warnings.append(f"bus from node {node_id}: voltage unknown; default 11 kV")
        bid = _unique_id(f"bus-{_sanitize_id(node_id)}", used_ids)
        buses.append(Bus(id=bid, name=node_id, vn_kv=kv))
        node_to_bus[node_id] = bid
        return bid

    for tn in ctx.find_by_local("TopologicalNode"):
        tnid = None
        for k, v in tn.attrib.items():
            if _localname(k) in ("ID", "id", "about"):
                tnid = v.lstrip("#")
        if tnid:
            add_bus(tnid, node_kv.get(tnid))
    # ConnectivityNodes not already mapped: treat as buses too
    for cn in ctx.find_by_local("ConnectivityNode"):
        cnid = None
        for k, v in cn.attrib.items():
            if _localname(k) in ("ID", "id", "about"):
                cnid = v.lstrip("#")
        if cnid and cnid not in node_to_bus:
            # try infer kv from connected? default
            add_bus(cnid, node_kv.get(cnid))

    if not buses:
        raise ValueError("No buses found in CIM file")

    # Terminal mapping: Terminal -> (conductingEquipment id, connectivityNode/topologicalNode ref)
    terminal_bus: dict[str, str] = {}  # terminal id -> bus id
    terminal_equip: dict[str, str] = {}  # terminal id -> equipment id
    for term in ctx.find_by_local("Terminal"):
        tid = None
        for k, v in term.attrib.items():
            if _localname(k) in ("ID", "id", "about"):
                tid = v.lstrip("#")
        # connectivity node ref
        cnode = None
        equip = None
        for c in term:
            ln = _localname(c.tag)
            if "ConnectivityNode" in ln or "TopologicalNode" in ln:
                cnode = _ref(c)
            if "ConductingEquipment" in ln or "PowerSystemResource" in ln:
                equip = _ref(c)
        # attributes
        if cnode is None:
            cnode = _attr(term, "connectivityNode") or _attr(term, "topologicalNode")
        if equip is None:
            equip = _attr(term, "ConductingEquipment")
        if tid:
            if cnode:
                busid = node_to_bus.get(cnode.lstrip("#"))
                if busid is None:
                    busid = add_bus(cnode.lstrip("#"), node_kv.get(cnode.lstrip("#")))
                terminal_bus[tid] = busid
            if equip:
                terminal_equip[tid] = equip.lstrip("#")

    # equipment id -> terminal id(s)
    equip_terminals: dict[str, list[str]] = {}
    for tid, eq in terminal_equip.items():
        equip_terminals.setdefault(eq, []).append(tid)

    # Helpers to get terminal bus for equipment
    def equip_bus(eq_id: str) -> str | None:
        ts = equip_terminals.get(eq_id, [])
        if not ts:
            return None
        return terminal_bus.get(ts[0])

    # ACLineSegment
    lines_out: list[Line] = []
    for seg in ctx.find_by_local("ACLineSegment"):
        sid = None
        for k, v in seg.attrib.items():
            if _localname(k) in ("ID", "id", "about"):
                sid = v.lstrip("#")
        ts = equip_terminals.get(sid or "", [])
        if len(ts) < 2:
            warnings.append(f"ACLineSegment {sid}: missing terminals; skipped")
            skipped.append("ACLineSegment")
            continue
        fb = terminal_bus.get(ts[0])
        tb = terminal_bus.get(ts[1])
        if not fb or not tb:
            warnings.append(f"ACLineSegment {sid}: terminal bus missing; skipped")
            skipped.append("ACLineSegment")
            continue
        length = None
        for c in seg:
            if _localname(c.tag) == "Conductor.length":
                length = _float(_text(c))
            if _localname(c.tag) == "ACLineSegment.length":
                length = _float(_text(c))
        if length is None:
            a = _attr(seg, "length")
            length = _float(a) if a else 0.0
        if length <= 0:
            warnings.append(f"ACLineSegment {sid}: length missing; assuming 1 km")
            length = 1.0
        # r/x/b from child ACLineSegmentPhase? or attributes r/x/bch
        r_total = x_total = b_total = 0.0
        for c in seg:
            ln = _localname(c.tag)
            if ln.endswith("r") or ln == "ACLineSegment.r":
                r_total = _float(_text(c))
            elif ln.endswith("x") or ln == "ACLineSegment.x":
                x_total = _float(_text(c))
            elif "bch" in ln.lower() or "susceptance" in ln.lower():
                b_total = _float(_text(c))
        # attributes fallback
        if r_total == 0 and _attr(seg, "r"):
            r_total = _float(_attr(seg, "r"))
        if x_total == 0 and _attr(seg, "x"):
            x_total = _float(_attr(seg, "x"))
        if b_total == 0 and _attr(seg, "bch"):
            b_total = _float(_attr(seg, "bch"))
        # ACLineSegmentPhaseC nested
        for ph in ctx.find_by_local("ACLineSegmentPhase"):
            # ensure belongs? skip ownership check
            pass
        # search nested phase elements under seg
        for e in seg.iter():
            ln = _localname(e.tag)
            if "r" == ln or ln.endswith(".r"):
                if _text(e):
                    r_total = _float(_text(e))
            if "x" == ln or ln.endswith(".x"):
                if _text(e):
                    x_total = _float(_text(e))
            if "bch" in ln.lower():
                if _text(e):
                    b_total = _float(_text(e))
        r_pk = r_total / length
        x_pk = x_total / length
        c_nf_pk = 0.0
        if b_total != 0:
            c_nf_pk = abs(b_total) / (2 * 3.1415926535 * _FREQUENCY_HZ * length) * 1e9
        max_i = 0.4
        # if there's a current limit, use it
        lines_out.append(Line(
            id=_unique_id(f"line-{sid}", used_ids),
            name=_name(seg) or sid or "line",
            from_bus=fb,
            to_bus=tb,
            length_km=length,
            r_ohm_per_km=r_pk,
            x_ohm_per_km=x_pk,
            c_nf_per_km=c_nf_pk,
            max_i_ka=max_i,
        ))
    counts["ACLineSegment"] = len(lines_out)

    # PowerTransformer
    transformers: list[Transformer2W] = []
    transformers3w: list[Transformer3W] = []
    for pt in ctx.find_by_local("PowerTransformer"):
        pid = None
        for k, v in pt.attrib.items():
            if _localname(k) in ("ID", "id", "about"):
                pid = v.lstrip("#")
        # find ends
        ends = [e for e in ctx.find_by_local("PowerTransformerEnd") if True]
        # filter ends whose PowerTransformer ref == pid
        my_ends = []
        for e in ends:
            ptref = None
            for c in e:
                if _localname(c.tag) == "PowerTransformerEnd.PowerTransformer":
                    ptref = _ref(c)
            if ptref and ptref.lstrip("#") == (pid or ""):
                my_ends.append(e)
        # also if no pid, collect all? fallback: all ends with same? keep all if one transformer
        if not my_ends and len(ctx.find_by_local("PowerTransformerEnd")) == 2 and len(ctx.find_by_local("PowerTransformer")) == 1:
            my_ends = list(ctx.find_by_local("PowerTransformerEnd"))
        if len(my_ends) < 2:
            warnings.append(f"PowerTransformer {pid}: needs at least 2 ends; skipped")
            skipped.append("PowerTransformer")
            continue
        # sort by endNumber
        def endnum(e):
            v = None
            for c in e:
                if _localname(c.tag).endswith("endNumber"):
                    v = _text(c)
            if v is None:
                a = _attr(e, "endNumber")
                v = a
            try:
                return int(float(v)) if v else 0
            except Exception:
                return 0
        my_ends.sort(key=endnum)

        def end_terminal(e):
            t = None
            for c in e:
                if "Terminal" in _localname(c.tag):
                    t = _ref(c)
            if t is None:
                t = _attr(e, "Terminal")
            return t

        def end_ratedU(e):
            for c in e:
                if "ratedU" in _localname(c.tag):
                    return _float(_text(c))
            a = _attr(e, "ratedU")
            return _float(a) if a else 0.0

        def end_ratedS(e):
            for c in e:
                if "ratedS" in _localname(c.tag):
                    return _float(_text(c))
            a = _attr(e, "ratedS")
            return _float(a) if a else 0.0

        def end_r(e):
            for c in e:
                if _localname(c.tag).endswith(".r") or _localname(c.tag) == "r":
                    return _float(_text(c))
            for k, v in e.attrib.items():
                if _localname(k) == "r":
                    return _float(v)
            return 0.0

        def end_x(e):
            for c in e:
                if _localname(c.tag).endswith(".x") or _localname(c.tag) == "x":
                    return _float(_text(c))
            for k, v in e.attrib.items():
                if _localname(k) == "x":
                    return _float(v)
            return 0.0

        if len(my_ends) >= 3:
            entries = []
            for end in my_ends[:3]:
                tid = end_terminal(end)
                bus_id = terminal_bus.get(tid.lstrip("#") if tid else "") if tid else None
                if not bus_id:
                    entries = []
                    break
                rated_u = end_ratedU(end)
                rated_s = end_ratedS(end)
                resistance, reactance = end_r(end), end_x(end)
                entries.append((bus_id, rated_u, rated_s, resistance, reactance, end))
            if len(entries) != 3 or len({e[0] for e in entries}) != 3:
                warnings.append(f"PowerTransformer {pid}: three ends lack distinct terminal buses; skipped")
                skipped.append("PowerTransformer")
                continue
            # CIM end ordering is not a guaranteed voltage order; sort by ratedU.
            entries.sort(key=lambda item: item[1], reverse=True)
            buses3 = [entry[0] for entry in entries]
            bus_kv = {b.id: b.vn_kv for b in buses}
            vns3 = [max(_kv(entry[1], bus_kv.get(entry[0])), 0.001) for entry in entries]
            sns3 = [max(_mva(entry[2]), 0.001) if entry[2] > 0 else 1.0 for entry in entries]
            if any(entry[2] <= 0 for entry in entries):
                warnings.append(f"PowerTransformer {pid}: ratedS missing on an end; 1 MVA used")
            pair_uk = []
            for ia, ib in ((0, 1), (1, 2), (0, 2)):
                a, b = entries[ia], entries[ib]
                s_pair = min(sns3[ia], sns3[ib])
                vk, vkr = _pair_percent([(a[3], a[4], vns3[ia]), (b[3], b[4], vns3[ib])], s_pair)
                if vk <= 0:
                    warnings.append(f"PowerTransformer {pid}: zero impedance between ends {ia + 1}-{ib + 1}; 10 % used")
                    vk, vkr = 10.0, 0.0
                pair_uk.append((vk, vkr, s_pair))
            ends3 = [entry[5] for entry in entries]
            raw_kinds = []
            for end in ends3:
                kind = _end_connection_kind(end)
                if kind in ("Yn", "Zn") and _end_grounded(end) is False:
                    kind = kind[0]
                raw_kinds.append(kind)
            has_yn = [k == "Yn" for k in raw_kinds]
            kinds3 = [
                ("Yn" if any(has_yn[j] for j in range(3) if j != i) else None) if k == "A" else k
                for i, k in enumerate(raw_kinds)
            ]
            clocks_raw = [_end_phase_angle_clock(end) for end in ends3]
            has_clock = any(c is not None for c in clocks_raw)
            c_hv = clocks_raw[0] or 0
            clock_mv = ((clocks_raw[1] or 0) - c_hv) % 12 if has_clock else 0
            clock_lv = ((clocks_raw[2] or 0) - c_hv) % 12 if has_clock else 0
            if all(k is not None for k in kinds3):
                kind_hv, kind_mv, kind_lv = kinds3
                odd_mv = (kind_hv[0] == "Y") != (kind_mv[0] == "Y")
                odd_lv = (kind_hv[0] == "Y") != (kind_lv[0] == "Y")
                if not has_clock:
                    clock_mv = 11 if odd_mv else 0
                    clock_lv = 11 if odd_lv else 0
                    warnings.append(
                        f"PowerTransformer {pid}: phaseAngleClock missing; clocks {clock_mv}/{clock_lv} used"
                    )
                elif (clock_mv % 2 == 1) != odd_mv or (clock_lv % 2 == 1) != odd_lv:
                    warnings.append(
                        f"PowerTransformer {pid}: phaseAngleClock {clock_mv}/{clock_lv} does not fit the "
                        f"{kind_hv.upper()}{kind_mv.lower()}{kind_lv.lower()} windings; both kept as in the file"
                    )
                vector_group3 = f"{kind_hv.upper()}{kind_mv.lower()}{clock_mv}{kind_lv.lower()}{clock_lv}"
                shift_mv = 30.0 * clock_mv
                shift_lv = 30.0 * clock_lv
                tags3 = {}
            else:
                shift_mv = 30.0 * clock_mv
                shift_lv = 30.0 * clock_lv
                assumed3 = _vector_group_3w(shift_mv, shift_lv)
                vector_group3, tags3 = assumed3["vector_group"], assumed3["tags"]
            transformers3w.append(Transformer3W(
                id=_unique_id(f"trafo3w-{pid}", used_ids), name=_name(pt) or pid or "transformer3w",
                hv_bus=buses3[0], mv_bus=buses3[1], lv_bus=buses3[2],
                sn_hv_mva=sns3[0], sn_mv_mva=sns3[1], sn_lv_mva=sns3[2],
                vn_hv_kv=vns3[0], vn_mv_kv=vns3[1], vn_lv_kv=vns3[2],
                vk_hv_percent=pair_uk[0][0], vkr_hv_percent=min(pair_uk[0][1], pair_uk[0][0] * .95),
                vk_mv_percent=pair_uk[1][0], vkr_mv_percent=min(pair_uk[1][1], pair_uk[1][0] * .95),
                vk_lv_percent=pair_uk[2][0], vkr_lv_percent=min(pair_uk[2][1], pair_uk[2][0] * .95),
                vector_group=vector_group3,
                shift_mv_degree=shift_mv,
                shift_lv_degree=shift_lv,
                tags=tags3,
            ))
            continue
        e1, e2 = my_ends[0], my_ends[1]

        t1 = end_terminal(e1)
        t2 = end_terminal(e2)
        b1 = terminal_bus.get(t1.lstrip("#") if t1 else "") if t1 else None
        b2 = terminal_bus.get(t2.lstrip("#") if t2 else "") if t2 else None
        if not b1 or not b2:
            warnings.append(f"PowerTransformer {pid}: terminal bus missing; skipped")
            skipped.append("PowerTransformer")
            continue
        ru1 = end_ratedU(e1)
        ru2 = end_ratedU(e2)
        rs = end_ratedS(e1) or end_ratedS(e2)
        if rs <= 0:
            rs = 1e6
            warnings.append(f"PowerTransformer {pid}: ratedS missing; default 1 MVA")
        r_ohm = end_r(e1) or end_r(e2)
        x_ohm = end_x(e1) or end_x(e2)
        # if per-end r/x, sum? use e1 values if present else e2
        r_ohm = end_r(e1)
        if r_ohm == 0:
            r_ohm = end_r(e2)
        x_ohm = end_x(e1)
        if x_ohm == 0:
            x_ohm = end_x(e2)
        # order hv/lv by ratedU
        if ru2 > ru1:
            hv_bus, lv_bus = b2, b1
            ru_hv, ru_lv = ru2, ru1
            e_hv, e_lv = e2, e1
        else:
            hv_bus, lv_bus = b1, b2
            ru_hv, ru_lv = ru1, ru2
            e_hv, e_lv = e1, e2
        vn_hv = ru_hv / 1000.0 if ru_hv > 1000 else (ru_hv if ru_hv > 0 else None)
        vn_lv = ru_lv / 1000.0 if ru_lv > 1000 else (ru_lv if ru_lv > 0 else None)
        # ratedU in CIM is volts typically
        if ru_hv > 1000:
            vn_hv = ru_hv / 1000.0
        else:
            # maybe already kV? assume volts
            vn_hv = ru_hv / 1000.0 if ru_hv > 0 else 11.0
        if ru_lv > 1000:
            vn_lv = ru_lv / 1000.0
        else:
            vn_lv = ru_lv / 1000.0 if ru_lv > 0 else 0.4
        # use bus voltages if available
        hvbus_obj = next((b for b in buses if b.id == hv_bus), None)
        lvbus_obj = next((b for b in buses if b.id == lv_bus), None)
        if hvbus_obj:
            vn_hv = hvbus_obj.vn_kv
        if lvbus_obj:
            vn_lv = lvbus_obj.vn_kv
        sn_mva = _mva(rs)
        # Both ends may carry impedance, each in ohms at its own ratedU.
        vk, vkr = _pair_percent(
            [
                (end_r(e1), end_x(e1), _kv(ru1, vn_hv if b1 == hv_bus else vn_lv)),
                (end_r(e2), end_x(e2), _kv(ru2, vn_hv if b2 == hv_bus else vn_lv)),
            ],
            sn_mva,
        )
        if vk <= 0:
            vk = 5.0
        kind_hv = _end_connection_kind(e_hv)
        kind_lv = _end_connection_kind(e_lv)
        if kind_hv in ("Yn", "Zn") and _end_grounded(e_hv) is False:
            kind_hv = kind_hv[0]
        if kind_lv in ("Yn", "Zn") and _end_grounded(e_lv) is False:
            kind_lv = kind_lv[0]
        if kind_hv == "A":
            kind_hv = "Yn" if kind_lv == "Yn" else None
        if kind_lv == "A":
            kind_lv = "Yn" if kind_hv == "Yn" else None
        clock_hv = _end_phase_angle_clock(e_hv)
        clock_lv = _end_phase_angle_clock(e_lv)
        has_clock = clock_hv is not None or clock_lv is not None
        clock = ((clock_lv or 0) - (clock_hv or 0)) % 12 if has_clock else 0
        if kind_hv is not None and kind_lv is not None:
            odd = (kind_hv[0] == "Y") != (kind_lv[0] == "Y")
            if not has_clock:
                clock = 11 if odd else 0
                warnings.append(f"PowerTransformer {pid}: phaseAngleClock missing; clock {clock} used")
            elif (clock % 2 == 1) != odd:
                warnings.append(
                    f"PowerTransformer {pid}: phaseAngleClock {clock} does not fit the "
                    f"{kind_hv.upper()}{kind_lv.lower()} windings; both kept as in the file"
                )
            vector_group = f"{kind_hv.upper()}{kind_lv.lower()}{clock}"
            shift = 30.0 * clock
            tags = {}
        else:
            shift = 30.0 * clock
            assumed = _vector_group({"shift_degree": shift})
            vector_group, tags = assumed["vector_group"], assumed["tags"]
        transformers.append(Transformer2W(
            id=_unique_id(f"trafo-{pid}", used_ids),
            name=_name(pt) or pid or "transformer",
            hv_bus=hv_bus,
            lv_bus=lv_bus,
            sn_mva=sn_mva,
            vn_hv_kv=vn_hv,
            vn_lv_kv=vn_lv,
            vk_percent=vk,
            vkr_percent=vkr,
            vector_group=vector_group,
            shift_degree=shift,
            tags=tags,
        ))
    counts["PowerTransformer"] = len(transformers)

    # EnergyConsumer -> Load
    loads: list[Load] = []
    for ec in ctx.find_by_local("EnergyConsumer"):
        eid = None
        for k, v in ec.attrib.items():
            if _localname(k) in ("ID", "id", "about"):
                eid = v.lstrip("#")
        ts = equip_terminals.get(eid or "", [])
        bus = terminal_bus.get(ts[0]) if ts else None
        if not bus:
            # try any terminal
            bus = equip_bus(eid or "")
        if not bus:
            warnings.append(f"EnergyConsumer {eid}: no terminal; skipped")
            skipped.append("EnergyConsumer")
            continue
        p = q = 0.0
        for c in ec:
            ln = _localname(c.tag)
            if ln.endswith("p") or ln.endswith(".p") or "activePower" in ln:
                p = _float(_text(c))
            if ln.endswith("q") or ln.endswith(".q") or "reactivePower" in ln:
                q = _float(_text(c))
        # attributes
        if p == 0:
            a = _attr(ec, "p")
            if a: p = _float(a)
        if q == 0:
            a = _attr(ec, "q")
            if a: q = _float(a)
        loads.append(Load(
            id=_unique_id(f"load-{eid}", used_ids),
            name=_name(ec) or eid or "load",
            bus=bus,
            p_mw=p / 1e6,
            q_mvar=q / 1e6,
        ))
    counts["EnergyConsumer"] = len(loads)

    # EnergySource -> ExternalGrid
    external_grids: list[ExternalGrid] = []
    for es in ctx.find_by_local("EnergySource"):
        eid = None
        for k, v in es.attrib.items():
            if _localname(k) in ("ID", "id", "about"):
                eid = v.lstrip("#")
        ts = equip_terminals.get(eid or "", [])
        bus = terminal_bus.get(ts[0]) if ts else None
        if not bus:
            bus = equip_bus(eid or "")
        if not bus:
            warnings.append(f"EnergySource {eid}: no terminal; skipped")
            skipped.append("EnergySource")
            continue
        external_grids.append(ExternalGrid(
            id=_unique_id(f"ext-{eid}", used_ids),
            name=_name(es) or eid or "ext",
            bus=bus,
            vm_pu=1.0,
            s_sc_max_mva=None,
        ))
    counts["EnergySource"] = len(external_grids)

    # SynchronousMachine -> Generator
    generators: list[Generator] = []
    for sm in ctx.find_by_local("SynchronousMachine"):
        eid = None
        for k, v in sm.attrib.items():
            if _localname(k) in ("ID", "id", "about"):
                eid = v.lstrip("#")
        ts = equip_terminals.get(eid or "", [])
        bus = terminal_bus.get(ts[0]) if ts else None
        if not bus:
            bus = equip_bus(eid or "")
        if not bus:
            warnings.append(f"SynchronousMachine {eid}: no terminal; skipped")
            skipped.append("SynchronousMachine")
            continue
        p = 0.0
        q = 0.0
        ratedS = 0.0
        for c in sm:
            ln = _localname(c.tag)
            if "p" == ln or ln.endswith(".p"):
                p = _float(_text(c))
            if "q" == ln or ln.endswith(".q"):
                q = _float(_text(c))
            if "ratedS" in ln:
                ratedS = _float(_text(c))
        if ratedS <= 0:
            ratedS = max(abs(p), 1.0) * 1.2 if p else 1e6
            warnings.append(f"SynchronousMachine {eid}: ratedS missing; estimated")
        sn = ratedS / 1e6 if ratedS > 1000 else (ratedS if ratedS > 0 else 1.0)
        # CIM ratedS in VA typically
        if ratedS > 1000:
            sn = ratedS / 1e6
        else:
            sn = ratedS if ratedS > 0 else 1.0
            if sn < 1:
                sn = 1.0
        generators.append(Generator(
            id=_unique_id(f"gen-{eid}", used_ids),
            name=_name(sm) or eid or "gen",
            bus=bus,
            p_mw=p / 1e6,
            vm_pu=1.0,
            sn_mva=sn,
        ))
    counts["SynchronousMachine"] = len(generators)

    motors: list[Motor] = []
    for machine in ctx.find_by_local("AsynchronousMachine"):
        eid = next((v.lstrip("#") for k, v in machine.attrib.items() if _localname(k) in ("ID", "id", "about")), None)
        ts = equip_terminals.get(eid or "", [])
        bus = terminal_bus.get(ts[0]) if ts else equip_bus(eid or "")
        if not bus:
            warnings.append(f"AsynchronousMachine {eid}: no terminal; skipped")
            skipped.append("AsynchronousMachine")
            continue
        values = {}
        for child in machine:
            key = _localname(child.tag).lower()
            if key in ("rateds", "ratedu", "p", "q"):
                values[key] = _float(_text(child))
        rated_s = values.get("rateds", 0.0)
        p_mech = values.get("p", 0.0)
        sn_mva = rated_s / 1e6 if rated_s > 1000 else rated_s
        p_mw = abs(p_mech / 1e6 if abs(p_mech) > 1000 else p_mech)
        if p_mw <= 0:
            p_mw = max(sn_mva * 0.8, 0.01)
            warnings.append(f"AsynchronousMachine {eid}: mechanical power unavailable; estimated at 80% ratedS")
        cos_phi = min(max(abs(values.get("p", p_mw)) / max(sn_mva, 1e-9), 0.1), 1.0)
        motors.append(Motor(
            id=_unique_id(f"motor-{eid}", used_ids), name=_name(machine) or eid or "motor",
            bus=bus, pn_mech_mw=p_mw, vn_kv=next((b.vn_kv for b in buses if b.id == bus), None),
            cos_phi=cos_phi,
        ))
    counts["AsynchronousMachine"] = len(motors)

    # ShuntCompensator
    shunts: list[Shunt] = []
    for sc_ in ctx.find_by_local("ShuntCompensator"):
        eid = None
        for k, v in sc_.attrib.items():
            if _localname(k) in ("ID", "id", "about"):
                eid = v.lstrip("#")
        ts = equip_terminals.get(eid or "", [])
        bus = terminal_bus.get(ts[0]) if ts else None
        if not bus:
            bus = equip_bus(eid or "")
        if not bus:
            warnings.append(f"ShuntCompensator {eid}: no terminal; skipped")
            skipped.append("ShuntCompensator")
            continue
        b_per = 0.0
        sections = 1.0
        for c in sc_:
            ln = _localname(c.tag)
            if "bPerSection" in ln:
                b_per = _float(_text(c))
            if "sections" in ln.lower():
                try:
                    sections = _float(_text(c))
                except Exception:
                    sections = 1.0
        if sections <= 0:
            sections = 1.0
        bv = next((b.vn_kv for b in buses if b.id == bus), 11.0)
        q_mvar = -b_per * (bv * 1000.0) ** 2 / 1e6 * sections
        shunts.append(Shunt(
            id=_unique_id(f"shunt-{eid}", used_ids),
            name=_name(sc_) or eid or "shunt",
            bus=bus,
            q_mvar=q_mvar,
            vn_kv=bv,
        ))
    counts["ShuntCompensator"] = len(shunts)

    # Unsupported classes
    unsupported = {"LoadBreakSwitch", "Disconnector", "Breaker", "Switch", "TapChanger", "PhaseTapChanger", "ThreeWindingTransformer", "StaticVarCompensator"}
    switch_classes = {"LoadBreakSwitch", "Disconnector", "Breaker", "Switch"}
    skipped_switches: list[str] = []
    for e in ctx.all:
        ln = _localname(e.tag)
        if ln in unsupported:
            skipped.append(ln)
            if ln in switch_classes:
                skipped_switches.append(ln)
    if skipped_switches:
        kinds_str = ", ".join(sorted(set(skipped_switches)))
        warnings.append(
            f"Skipped {len(skipped_switches)} switching device(s) ({kinds_str}); "
            "connections across breakers and disconnectors are not imported."
        )

    grid = VoltGrid(
        id=_sanitize_id(grid_id, "imported-cgmes"),
        name=name if name else "Imported CGMES",
        sn_mva=_SYSTEM_BASE_MVA,
        buses=buses,
        external_grids=external_grids,
        lines=lines_out,
        transformers=transformers,
        transformers3w=transformers3w,
        motors=motors,
        loads=loads,
        generators=generators,
        shunts=shunts,
    )
    all_trafos = [*transformers, *transformers3w]
    if any("vector_group_assumed" in t.tags for t in all_trafos):
        warnings.append(_assumed_group_warning(all_trafos))
    report = {
        "warnings": warnings,
        "skipped": skipped,
        "counts": counts,
    }
    return grid, report


def parse_cgmes_file(path) -> tuple[VoltGrid, dict]:
    text = Path(path).read_text(encoding="utf-8")
    return parse_cgmes_text(text)
