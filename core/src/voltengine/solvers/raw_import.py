"""Import PSS/E RAW text into the canonical VoltGrid v1.0 model.

The parser expects the classic RAW layout described in the task: three
title lines, numbered data blocks terminated by a ``Q`` record, and a
final ``0`` end-of-data record.  Supported blocks are 0 (bus), 1 (load),
2 (fixed shunt), 3 (generator), 4 (branch) and 5 (two-winding
transformer, four-line records whose fourth line starts with
``R1_2, X1_2, SBASE1_2``).  Blocks 6-10 and any other numbered blocks are
counted in ``skipped_sections`` instead of failing the import.

Conversions and limits, following the task specification:

- Bus ``IDE`` 1 (swing) becomes an :class:`ExternalGrid`; its
  ``s_sc_max_mva`` is estimated from a generator ``MBASE`` on that bus
  when present, otherwise it defaults to 1000 MVA with a warning.
  ``IDE`` 4 becomes a slack :class:`Generator` (the generator record is
  suppressed for swing buses, where the external grid takes its place).
- RAW powers are scaled by 1/100, so a load ``PL`` of 25 becomes
  ``p_mw=0.25`` (``PL/100``); the same scaling is applied to ``QL``,
  ``PGEN``/``QGEN``/``QT``/``QB`` and fixed-shunt ``GL``/``BL``.
- Branch ``RATEA`` (MVA) becomes ``max_i_ka`` approximated as
  ``RATEA / (sqrt(3) * BASKV)``; branch ``R``/``X``/``B`` are per-unit on
  a 100 MVA base and are converted using the from-bus base impedance
  and the ``LEN`` field (1 km assumed, with a warning, when absent).
- Transformer percent impedances are ``X1_2 * 100 / SBASE1_2`` and
  ``R1_2 * 100 / SBASE1_2``.  A missing or unrecognised vector group
  falls back to one matching the phase shift (or ``Dyn11`` in the legacy
  layout) with a warning, and a tap ratio is taken from the winding
  ``WINDV``/tap fields when parseable, otherwise 1.0.
- Constant-current/impedance load parts, area interchange, DC lines,
  impedance loads, three-winding transformers and switched shunts are
  not modelled: they are warned about or counted as skipped.
"""

from __future__ import annotations

from collections.abc import Sequence
import math
import re
from pathlib import Path

from voltengine.cgm.models import (
    Bus,
    ExternalGrid,
    Generator,
    Line,
    Load,
    Motor,
    Shunt,
    Transformer2W,
    Transformer3W,
    Switch,
    VoltGrid,
)
from voltengine.solvers.import_pandapower import _vector_group, _vector_group_3w, real_mw_limit

_SYSTEM_BASE_MVA = 100.0
_DEFAULT_FREQUENCY_HZ = 50.0
_DEFAULT_COS_PHI = 0.85
_DEFAULT_RX = 0.1
_KNOWN_VECTOR_GROUPS: dict[str, tuple[str, float]] = {
    "DYN11": ("Dyn11", 330.0),
    "DYN1": ("Dyn1", 30.0),
    "YNYN0": ("YNyn0", 0.0),
    "YYN0": ("Yyn0", 0.0),
    "YGN": ("Yyn0", 0.0),
}
_IEC_VECTOR_GROUP_RE = re.compile(r"^(YN|ZN|Y|Z|D)(YN|ZN|AN?|Y|Z|D)(\d*)$", re.IGNORECASE)
_IEC_3W_VECTOR_GROUP_RE = re.compile(
    r"^(YN|ZN|Y|Z|D)(YN|ZN|AN?|Y|Z|D)(\d*)(YN|ZN|AN?|Y|Z|D)(\d*)$",
    re.IGNORECASE,
)


def _named_vector_group(token: str, shift_degree: float, hv_first: bool) -> str | None:
    """Parse an IEC two-winding vector group name into canonical form, or None."""
    cleaned = re.sub(r"[^A-Za-z0-9]+", "", token)
    match = _IEC_VECTOR_GROUP_RE.match(cleaned)
    if not match:
        return None
    first, second, clock_str = match.groups()
    # Only a capital first winding and a small second one ("YNd11", "Ynd11") say which side is which.
    # "YND11", "DYn11" and "ynd11" do not, so there the order of the record counts.
    if not (first[0].isupper() and second.islower()):
        if first[0].islower() and second[0].isupper():
            return None
        same_both_ways = first.upper() == second.upper() and int(clock_str or 0) in (0, 6)
        if not hv_first and not same_both_ways:
            return None
    hv = first.upper()
    if second.lower() in ("a", "an"):
        if hv != "YN":
            return None
        lv = "yn"
    else:
        lv = second.lower()
    base = f"{hv}{lv}"
    if clock_str:
        clock = int(clock_str)
        return f"{base}{clock}" if 0 <= clock <= 11 else None
    clock = round(shift_degree / 30.0) % 12
    odd = (hv[0] == "Y") != (lv[0] == "y")
    if (clock % 2 == 1) != odd:
        return base
    return f"{base}{clock}"


def _named_vector_group_3w(token: str, shift_mv: float, shift_lv: float) -> str | None:
    """Parse an IEC three-winding vector group name into canonical form, or None."""
    cleaned = re.sub(r"[^A-Za-z0-9]+", "", token)
    match = _IEC_3W_VECTOR_GROUP_RE.match(cleaned)
    if not match:
        return None
    first, second, clock2_str, third, clock3_str = match.groups()
    hv = first.upper()
    parts: list[str] = []
    for w in (second, third):
        if w.lower() in ("a", "an"):
            if hv != "YN":
                return None
            parts.append("yn")
        else:
            parts.append(w.lower())
    mv, lv = parts

    def _clock_part(clock_str: str, shift: float, w: str, allow_fill: bool) -> str | None:
        if clock_str:
            clock = int(clock_str)
            return str(clock) if 0 <= clock <= 11 else None
        if not allow_fill:
            return ""
        clock = round(shift / 30.0) % 12
        odd = (hv[0] == "Y") != (w[0] == "y")
        return str(clock) if (clock % 2 == 1) == odd else ""

    # Keep a last-winding-only number (e.g. "Yyd0", "YNynyn0") unchanged on round trips.
    c2 = _clock_part(clock2_str, shift_mv, mv, not clock3_str)
    c3 = _clock_part(clock3_str, shift_lv, lv, True)
    if c2 is None or c3 is None:
        return None
    return f"{hv}{mv}{c2}{lv}{c3}"


def reorder_group_3w(
    group: str, order: Sequence[int], shifts: Sequence[float]
) -> str | None:
    """Write a three-winding group with its windings in another order, or None if it cannot be read.

    ``order[i]`` is the present place of the winding that comes at place i. ``shifts`` are the phase
    shifts of the windings in their present order; they fill in a clock number the group leaves out.
    """
    match = _IEC_3W_VECTOR_GROUP_RE.match(group)
    if not match:
        return None
    first, second, clock2, third, clock3 = match.groups()
    kinds = (first, second, third)
    clocks = [0] + [
        int(text) if text else round((shift - shifts[0]) / 30.0)
        for text, shift in ((clock2, shifts[1]), (clock3, shifts[2]))
    ]
    a, b, c = order
    return (
        f"{kinds[a].upper()}{kinds[b].lower()}{(clocks[b] - clocks[a]) % 12}"
        f"{kinds[c].lower()}{(clocks[c] - clocks[a]) % 12}"
    )


def _group_3w_in_record_order(token: str, t3: dict) -> str | None:
    """The group of a three-winding record. Its name starts with the winding of the highest voltage."""
    vns = (t3["vn_hv_kv"], t3["vn_mv_kv"], t3["vn_lv_kv"])
    shifts = (0.0, t3["shift_mv_degree"], t3["shift_lv_degree"])
    by_voltage = sorted(range(3), key=lambda w: -vns[w])
    in_name = [shifts[w] for w in by_voltage]
    named = _named_vector_group_3w(token, in_name[1] - in_name[0], in_name[2] - in_name[0])
    if named is None or by_voltage == [0, 1, 2]:
        return named
    # As for two windings: only a capital first winding and small others say which side is which.
    letters = re.sub(r"[^A-Za-z]+", "", token)
    lead = re.match("YN|ZN|Y|Z|D", letters)
    if lead is None or not letters[lead.end():].islower():
        return None
    return reorder_group_3w(named, [by_voltage.index(w) for w in range(3)], in_name)


def _assumed_group_warning(transformers: Sequence[Transformer2W | Transformer3W]) -> str:
    """One warning for all units whose vector group the file does not give."""
    names = [t.name or t.id for t in transformers if "vector_group_assumed" in t.tags]
    more = f" and {len(names) - 5} more" if len(names) > 5 else ""
    return (
        "The file gives no vector group for these transformers, so one that fits their phase shift was "
        f"assumed. Enter the real one before you study earth faults: {', '.join(names[:5])}{more}."
    )


def _split_record(line: str) -> list[str]:
    fields: list[str] = []
    current: list[str] = []
    quote: str | None = None
    for char in line:
        if quote is not None:
            current.append(char)
            if char == quote:
                quote = None
        elif char in ("'", '"'):
            quote = char
            current.append(char)
        elif char == ",":
            fields.append("".join(current).strip().strip("'\"").strip())
            current = []
        else:
            current.append(char)
    fields.append("".join(current).strip().strip("'\"").strip())
    return fields


def _s(fields: list[str], index: int, default: str = "") -> str:
    if 0 <= index < len(fields):
        value = fields[index].strip().strip("'\"").strip()
        return value if value else default
    return default


def _f(fields: list[str], index: int, default: float = 0.0) -> float:
    token = _s(fields, index)
    if not token:
        return default
    try:
        return float(token)
    except ValueError:
        return default


def _i(fields: list[str], index: int, default: int = 0) -> int:
    token = _s(fields, index)
    if not token:
        return default
    try:
        return int(float(token))
    except ValueError:
        return default


def _sanitize_id_part(token: str, fallback: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.:-]+", "-", token.strip()).strip("-")
    return cleaned or fallback


def _bus_token(token: str) -> str:
    cleaned = token.strip().strip("'\"").strip()
    try:
        return str(int(float(cleaned)))
    except ValueError:
        return _sanitize_id_part(cleaned, "unknown")


def _unique_id(base: str, used: set[str]) -> str:
    candidate = _sanitize_id_part(base, "element")
    if candidate not in used:
        used.add(candidate)
        return candidate
    suffix = 2
    while f"{candidate}-{suffix}" in used:
        suffix += 1
    unique = f"{candidate}-{suffix}"
    used.add(unique)
    return unique


_SECTION_HEADER_RE = re.compile(r"^([+-]?\d+)\s*(?:/\s*(.*))?$")


def _psse_section_index(comment: str, position: int) -> int:
    begin = comment.split("BEGIN", 1)[1] if "BEGIN" in comment else comment
    target = begin.strip()
    if "FIXED SHUNT" in target:
        return 2
    if "GENERATOR" in target:
        return 3
    if "TRANSFORMER" in target:
        return 5
    if "BRANCH" in target:
        return 4
    if target.startswith("LOAD DATA") or target == "LOAD":
        return 1
    if target.startswith("BUS"):
        return 0
    if comment:
        return 6 + position
    return (0, 1, 3, 4, 5)[position] if position < 5 else 6 + position


def _collect_blocks(
    lines: list[str],
) -> tuple[dict[int, list[list[str]]], dict[int, int], list[str], str, bool]:
    data: dict[int, list[list[str]]] = {section: [] for section in range(6)}
    skipped: dict[int, int] = {}
    warnings: list[str] = []

    first = next((idx for idx, line in enumerate(lines) if line.strip()), None)
    if first is None:
        return data, skipped, warnings, "", False
    first_text = lines[first].strip()
    title = "" if re.fullmatch(r"[+-]?\d+", first_text) else first_text.strip("'\"").strip()
    index = first if re.fullmatch(r"[+-]?\d+", first_text) else min(first + 3, len(lines))

    seen: set[int] = set()
    seen_nonzero = False
    sequential = False
    seq_pos = 0
    current: int | None = None
    buffer: list[list[str]] = []

    def flush() -> None:
        nonlocal buffer
        if current is None:
            buffer = []
            return
        if current in data:
            data[current].extend(buffer)
        else:
            skipped[current] = skipped.get(current, 0) + len(buffer)
            if not buffer:
                skipped.setdefault(current, 0)
        buffer = []

    while index < len(lines):
        raw = lines[index]
        stripped = raw.strip()
        index += 1
        if not stripped or stripped.startswith("!") or stripped.startswith("@!"):
            continue
        header = _SECTION_HEADER_RE.match(stripped)
        comment_upper = (header.group(2) or "").upper() if header is not None else ""
        if header is not None and (
            current is None or "BEGIN" in comment_upper or "END OF" in comment_upper
        ):
            if current is not None:
                flush()
            number = int(header.group(1))
            comment = (header.group(2) or "").upper()
            if number == 0 and 0 in seen and not seen_nonzero:
                sequential = True
            if sequential:
                current = _psse_section_index(comment, seq_pos)
                seq_pos += 1
                seen.add(0)
            else:
                if number == 0 and 0 in seen:
                    break
                current = number
                seen.add(number)
                seen_nonzero = seen_nonzero or number != 0
                if number == 0:
                    seq_pos += 1
            buffer = []
            continue
        if current is None:
            if stripped.upper() == "Q" or stripped.upper().startswith("Q,"):
                continue
            warnings.append(f"ignoring line outside RAW block: {stripped[:80]!r}")
            continue
        if stripped.upper() == "Q" or stripped.upper().startswith("Q,"):
            flush()
            current = None
            continue
        buffer.append(_split_record(raw))

    if current is not None:
        warnings.append(
            f"RAW section {current} unterminated (missing Q); records processed anyway"
        )
        flush()
    for section in sorted(skipped):
        warnings.append(
            f"RAW section {section} skipped: {skipped[section]} record(s) unsupported/ignored"
        )
    return data, skipped, warnings, title, sequential


def _header_base_and_freq(lines: list[str]) -> tuple[float, int]:
    """Return (SBASE MVA, frequency_hz) from the PSS(R)E IC record (line 2)."""
    for line in lines[:6]:
        stripped = line.strip()
        if stripped.startswith("@!"):
            continue
        match = re.match(
            r"0\s*,\s*([0-9]*\.?[0-9]+|[0-9]+\.)\s*,\s*\d+(?:\s*,\s*\d+\s*,\s*\d+\s*,\s*([0-9]*\.?[0-9]+|[0-9]+\.))?",
            stripped,
        )
        if match:
            sbase = float(match.group(1))
            freq = _DEFAULT_FREQUENCY_HZ
            if match.group(2):
                parsed_freq = float(match.group(2))
                if abs(parsed_freq - 60.0) < 1.0:
                    freq = 60.0
            return (sbase if sbase > 0 else _SYSTEM_BASE_MVA), int(freq)
        if stripped:
            break
    return _SYSTEM_BASE_MVA, int(_DEFAULT_FREQUENCY_HZ)


def _header_rev(lines: list[str]) -> float | None:
    """Return REV from the PSS(R)E IC record (line 2), or None if not given."""
    for line in lines[:6]:
        stripped = line.strip()
        if stripped.startswith("@!"):
            continue
        match = re.match(r"0\s*,\s*(?:[0-9]*\.?[0-9]+|[0-9]+\.)\s*,\s*(\d+(?:\.\d+)?)", stripped)
        if match:
            return float(match.group(1))
        if stripped:
            break
    return None


def parse_raw_text(
    text: str,
    grid_id: str = "imported-raw",
    name: str | None = None,
) -> tuple[VoltGrid, dict]:
    raw_lines = text.splitlines()
    data, skipped, warnings, title, psse_sequential = _collect_blocks(raw_lines)
    system_base_mva, frequency_hz = _header_base_and_freq(raw_lines)
    header_rev = _header_rev(raw_lines)
    # VoltEngine wrote 0.9 x MBASE as PT before it knew the MW limit of a generator.
    invented_pt = any(line.rstrip().endswith("/ VoltEngine RAW export") for line in raw_lines[:6])
    used_ids: set[str] = set()

    buses: list[Bus] = []
    bus_info: dict[str, dict] = {}
    shunts: list[Shunt] = []
    shunt_counter: dict[str, int] = {}

    def next_shunt_id(bus_id: str) -> str:
        shunt_counter[bus_id] = shunt_counter.get(bus_id, 0) + 1
        return _unique_id(f"shunt-{bus_id}-{shunt_counter[bus_id]}", used_ids)

    for fields in data[0]:
        if not fields or not fields[0]:
            continue
        raw_i = _bus_token(fields[0])
        bus_id = f"bus-{raw_i}"
        if bus_id in bus_info:
            warnings.append(f"duplicate bus {raw_i}; keeping first record")
            continue
        vn_kv = _f(fields, 2)
        if vn_kv <= 0:
            warnings.append(f"bus {bus_id}: BASKV missing/invalid; using 1.0 kV")
            vn_kv = 1.0
        bus_name = _s(fields, 1) or bus_id
        ide = _i(fields, 3, 2)
        if psse_sequential:
            ide = {1: 2, 2: 2, 3: 1}.get(ide, ide)
        if psse_sequential:
            vm = _f(fields, 7, 1.0)
            va = _f(fields, 8)
            gl = 0.0
            bl = 0.0
            zone_token = _s(fields, 5)
        else:
            vm = _f(fields, 6, 1.0)
            va = _f(fields, 7)
            gl = _f(fields, 4)
            bl = _f(fields, 5)
            zone_token = _s(fields, 11)
        bus = Bus(
            id=_unique_id(bus_id, used_ids),
            name=bus_name,
            vn_kv=vn_kv,
            zone=zone_token or None,
            in_service=not (psse_sequential and ide == 4),  # PSS/E: 4 = disconnected bus
        )
        buses.append(bus)
        bus_info[bus.id] = {
            "raw": raw_i,
            "ide": ide,
            "vm": vm,
            "va": va,
            "vn_kv": vn_kv,
            "name": bus_name,
        }
        if gl != 0.0 or bl != 0.0:
            if gl < 0:
                warnings.append(f"bus {bus.id}: negative GL clamped to 0")
            shunts.append(
                Shunt(
                    id=next_shunt_id(bus.id),
                    name=f"Bus shunt {bus.id}",
                    bus=bus.id,
                    p_mw=max(gl / 100.0, 0.0),
                    q_mvar=-bl / 100.0,
                    vn_kv=vn_kv,
                    in_service=True,
                )
            )

    def known_bus(fields: list[str], kind: str) -> str | None:
        raw_i = _bus_token(fields[0]) if fields else ""
        bus_id = f"bus-{raw_i}"
        if bus_id not in bus_info:
            warnings.append(f"{kind} at bus {raw_i or '?'} skipped: unknown bus")
            return None
        return bus_id

    loads: list[Load] = []
    load_counter: dict[str, int] = {}
    for fields in data[1]:
        if not fields or not fields[0]:
            continue
        bus_id = known_bus(fields, "load")
        if bus_id is None:
            continue
        if any(_f(fields, idx) != 0.0 for idx in (7, 8, 9, 10)):
            warnings.append(
                f"load at {bus_id}: IP/IQ/YP/YQ ignored; constant power PL/QL only"
            )
        scaling = _f(fields, 12, 1.0)
        if scaling <= 0:
            scaling = 1.0
        load_counter[bus_id] = load_counter.get(bus_id, 0) + 1
        if psse_sequential:
            load_p_mw = _f(fields, 5)
            load_q_mvar = _f(fields, 6)
            # SCALE is a yes/no flag here. Older VoltEngine exports put the scaling factor in it.
            if scaling != 1.0:
                warnings.append(f"load at {bus_id}: SCALE = {scaling:g} read as a scaling factor")
        else:
            load_p_mw = _f(fields, 5) / 100.0
            load_q_mvar = _f(fields, 6) / 100.0
        loads.append(
            Load(
                id=_unique_id(f"load-{bus_id}-{load_counter[bus_id]}", used_ids),
                name=_s(fields, 1),
                bus=bus_id,
                p_mw=load_p_mw,
                q_mvar=load_q_mvar,
                scaling=scaling,
                in_service=_i(fields, 2, 1) != 0,
            )
        )

    for fields in data[2]:
        if not fields or not fields[0]:
            continue
        bus_id = known_bus(fields, "fixed shunt")
        if bus_id is None:
            continue
        if psse_sequential:
            gl_mw = _f(fields, 3)
            bl_mvar = _f(fields, 4)
            shunt_stat = _i(fields, 2, 1)
        else:
            gl_mw = _f(fields, 1) / 100.0
            bl_mvar = _f(fields, 2) / 100.0
            shunt_stat = _i(fields, 3, 1)
        shunt_q_mvar = -bl_mvar
        if gl_mw == 0.0 and bl_mvar == 0.0:
            warnings.append(f"fixed shunt at {bus_id}: GL=BL=0; skipped")
            continue
        if gl_mw < 0:
            warnings.append(f"fixed shunt at {bus_id}: negative GL clamped to 0")
        shunts.append(
            Shunt(
                id=next_shunt_id(bus_id),
                name=f"Shunt {bus_id}",
                bus=bus_id,
                p_mw=max(gl_mw, 0.0),
                q_mvar=shunt_q_mvar,
                vn_kv=bus_info[bus_id]["vn_kv"],
                in_service=shunt_stat != 0,
            )
        )

    generators: list[Generator] = []
    motors: list[Motor] = []
    gen_counter: dict[str, int] = {}
    swing_machines_by_bus: dict[str, list[tuple[float, float, float, bool]]] = {}
    for fields in data[3]:
        if not fields or not fields[0]:
            continue
        bus_id = known_bus(fields, "generator")
        if bus_id is None:
            continue
        info = bus_info[bus_id]
        if psse_sequential:
            mbase = _f(fields, 9)
            zr = _f(fields, 10)
            zx = _f(fields, 11)
            p_mw = _f(fields, 2)
            q_mw = _f(fields, 3)
            vs = _f(fields, 6)
            ireg = _i(fields, 7)
            if ireg != 0 and str(ireg) != str(info["raw"]):
                warnings.append(
                    f"generator at {bus_id}: regulates bus {ireg} in PSS/E; "
                    "using own-bus saved voltage as setpoint"
                )
                vs = info["vm"]
            stat = _i(fields, 15, 1)
            max_q = _f(fields, 4) or None
            min_q = _f(fields, 5) or None
        else:
            mbase = _f(fields, 10)
            zr = _f(fields, 11)
            zx = _f(fields, 12)
            p_mw = _f(fields, 4) / 100.0
            q_mw = _f(fields, 5) / 100.0
            vs = _f(fields, 8)
            stat = _i(fields, 2, 1)
            min_q = _f(fields, 7) / 100.0 if len(fields) > 7 and _s(fields, 7) else None
            if min_q == 0.0:
                min_q = None
            max_q = _f(fields, 6) / 100.0 if _f(fields, 6) > 0 else None
        if zr < 0:
            warnings.append(f"generator at {bus_id}: negative ZR clamped to 0")
            zr = 0.0
        if info["ide"] == 1:
            swing_machines_by_bus.setdefault(bus_id, []).append(
                (mbase, zr, zx, stat != 0)
            )
            continue
        if p_mw < 0:
            gen_counter[bus_id] = gen_counter.get(bus_id, 0) + 1
            ident = f"{bus_id}-{gen_counter[bus_id]}"
            if (max_q or 0.0) != (min_q or 0.0):
                warnings.append(
                    f"generator at {bus_id}: draws {-p_mw:g} MW; its voltage control is not kept"
                )
            if q_mw > 0:
                warnings.append(
                    f"generator at {bus_id}: draws power and supplies reactive power, imported as "
                    "a load; its fault current is not modelled"
                )
                loads.append(
                    Load(
                        id=_unique_id(f"load-machine-{ident}", used_ids),
                        name=_s(fields, 1),
                        bus=bus_id,
                        p_mw=-p_mw,
                        q_mvar=-q_mw,
                        in_service=stat != 0,
                    )
                )
                continue
            s_mva = math.hypot(p_mw, q_mw)
            rated_mva = mbase if mbase > 0 else s_mva
            cos_phi = -p_mw / s_mva
            motors.append(
                Motor(
                    id=_unique_id(f"motor-{ident}", used_ids),
                    name=_s(fields, 1),
                    bus=bus_id,
                    kind="synchronous",
                    pn_mech_mw=rated_mva * cos_phi,
                    efficiency_percent=100.0,
                    cos_phi=cos_phi,
                    loading_percent=100.0 * s_mva / rated_mva,
                    vn_kv=info["vn_kv"],
                    xdss_pu=zx if zx > 0 else None,
                    rx=zr / zx if zx > 0 else None,
                    in_service=stat != 0,
                )
            )
            continue
        if mbase > 0:
            sn_mva = mbase
        else:
            sn_mva = max(abs(p_mw), abs(q_mw), 1.0)
            warnings.append(
                f"generator at {bus_id}: MBASE missing; sn_mva estimated as {sn_mva} MVA"
            )
        vn_kv = info["vn_kv"]
        if zx > 0:
            xdss_pu: float | None = zx
            rdss_ohm: float | None = zr * (vn_kv * vn_kv) / sn_mva
        else:
            xdss_pu = None
            rdss_ohm = None
            warnings.append(
                f"generator at {bus_id}: ZX missing/non-positive; xdss_pu left unset"
            )
        cos_phi = _DEFAULT_COS_PHI
        warnings.append(f"generator at {bus_id}: cos_phi not in RAW; using {_DEFAULT_COS_PHI}")
        vm_pu = vs if vs > 0 else (info["vm"] if info["vm"] > 0 else 1.0)
        # PT equal to MBASE says the same as an empty limit. Before revision 35 there is no NREG
        # field, so field 17 is not PT.
        max_p_mw: float | None = None
        if psse_sequential and (header_rev is None or header_rev >= 35):
            pt_token = _s(fields, 17)
            if pt_token:
                try:
                    pt_val = float(pt_token)
                except ValueError:
                    pt_val = None
                if pt_val is not None:
                    if mbase > 0 and (
                        pt_val == mbase or invented_pt and abs(pt_val - 0.9 * mbase) <= 1e-3
                    ):
                        max_p_mw = None
                    elif p_mw > pt_val:
                        if pt_val > 0:
                            max_p_mw = real_mw_limit(pt_val, sn_mva)
                            if max_p_mw is not None:
                                warnings.append(
                                    f"generator at {bus_id}: gives {p_mw:g} MW, above its limit PT of "
                                    f"{pt_val:g} MW; both kept as in the file"
                                )
                        else:
                            warnings.append(
                                f"generator at {bus_id}: gives {p_mw:g} MW, above its limit PT of "
                                f"{pt_val:g} MW; PT is not used"
                            )
                    else:
                        max_p_mw = real_mw_limit(pt_val, sn_mva)
        gen_counter[bus_id] = gen_counter.get(bus_id, 0) + 1
        generators.append(
            Generator(
                id=_unique_id(f"gen-{bus_id}-{gen_counter[bus_id]}", used_ids),
                name=_s(fields, 1),
                bus=bus_id,
                p_mw=p_mw,
                vm_pu=vm_pu,
                sn_mva=sn_mva,
                max_p_mw=max_p_mw,
                vn_kv=vn_kv,
                xdss_pu=xdss_pu,
                rdss_ohm=rdss_ohm,
                cos_phi=cos_phi,
                min_q_mvar=min_q,
                max_q_mvar=max_q,
                slack=info["ide"] == 4 and not psse_sequential,
                in_service=stat != 0,
            )
        )

    external_grids: list[ExternalGrid] = []
    for bus in buses:
        info = bus_info[bus.id]
        if info["ide"] != 1:
            continue
        active_machines = [
            (mbase, zr, zx)
            for mbase, zr, zx, in_service in swing_machines_by_bus.get(bus.id, [])
            if in_service
        ]
        y_mva = 0j
        z_count = 0
        for mbase, zr, zx in active_machines:
            if mbase > 0 and zx >= 0 and (zx > 0 or zr > 0):
                y_mva += mbase / complex(zr, zx)
                z_count += 1
        if z_count > 0 and abs(y_mva) > 0:
            s_sc_max = abs(y_mva)
            z_eq = 1.0 / y_mva
            if z_eq.imag > 0:
                rx_val = max(z_eq.real, 0.0) / z_eq.imag
                warnings.append(
                    f"external grid at {bus.id}: s_sc_max_mva={s_sc_max:.2f} MVA, "
                    f"rx_max={rx_val:.4f} derived from {z_count} machine ZSORCE(s)"
                )
            else:
                rx_val = _DEFAULT_RX
                warnings.append(
                    f"external grid at {bus.id}: ZX missing in ZSORCE; rx_max default {_DEFAULT_RX}"
                )
        else:
            total_mbase = sum(mbase for mbase, _, _ in active_machines if mbase > 0)
            rx_val = _DEFAULT_RX
            if total_mbase > 0:
                s_sc_max = total_mbase
                warnings.append(
                    f"external grid at {bus.id}: s_sc_max_mva estimated from generator MBASE ({total_mbase} MVA)"
                )
            else:
                s_sc_max = 1000.0
                warnings.append(
                    f"external grid at {bus.id}: no generator MBASE; s_sc_max_mva default 1000 MVA"
                )
            warnings.append(
                f"external grid at {bus.id}: ZSORCE missing; rx_max default {_DEFAULT_RX}"
            )
        external_grids.append(
            ExternalGrid(
                id=_unique_id(f"ext-{bus.id}", used_ids),
                name=bus.name or f"External grid {info['raw']}",
                bus=bus.id,
                vm_pu=info["vm"] if info["vm"] > 0 else 1.0,
                va_degree=info["va"],
                s_sc_max_mva=s_sc_max,
                s_sc_min_mva=s_sc_max,
                rx_max=rx_val,
                rx_min=rx_val,
                in_service=True,
            )
        )

    lines_out: list[Line] = []
    for fields in data[4]:
        if len(fields) < 6 or not fields[0] or not _s(fields, 1):
            warnings.append("branch record malformed; skipped")
            continue
        raw_i = _bus_token(fields[0])
        raw_j = _bus_token(_s(fields, 1))
        from_bus = f"bus-{raw_i}"
        to_bus = f"bus-{raw_j}"
        if from_bus not in bus_info or to_bus not in bus_info:
            warnings.append(f"branch {raw_i}-{raw_j} skipped: unknown bus")
            continue
        if from_bus == to_bus:
            warnings.append(f"branch {raw_i}-{raw_j} skipped: connects a bus to itself")
            continue
        ckt_raw = _s(fields, 2)
        ckt = _sanitize_id_part(ckt_raw, "1")
        resistance = _f(fields, 3)
        reactance = _f(fields, 4)
        susceptance = _f(fields, 5)
        if psse_sequential:
            ratea = _f(fields, 7)
            len_26 = _f(fields, 26) if len(fields) > 26 else 0.0
            len_25 = _f(fields, 25) if len(fields) > 25 else 0.0
            length_km = len_26 if len_26 > 0 else len_25
        else:
            ratea = _f(fields, 6)
            length_km = _f(fields, 13) if len(fields) > 13 else 0.0
        if length_km <= 0:
            warnings.append(f"branch {raw_i}-{raw_j}: LEN missing; assuming 1.0 km")
            length_km = 1.0
        vn_from = bus_info[from_bus]["vn_kv"]
        zbase_ohm = vn_from * vn_from / system_base_mva
        if resistance < 0 or reactance < 0:
            warnings.append(f"branch {raw_i}-{raw_j}: negative R/X clamped to 0")
        r_ohm_per_km = max(resistance, 0.0) * zbase_ohm / length_km
        x_ohm_per_km = max(reactance, 0.0) * zbase_ohm / length_km
        c_nf_per_km = 0.0
        if susceptance > 0 and zbase_ohm > 0:
            c_nf_per_km = (susceptance / zbase_ohm) / (2.0 * math.pi * float(frequency_hz)) * 1e9 / length_km
        if ratea > 0 and vn_from > 0:
            max_i_ka = ratea / (math.sqrt(3.0) * vn_from)
        else:
            max_i_ka = 1.0
            warnings.append(f"branch {raw_i}-{raw_j}: RATEA missing; max_i_ka default 1.0 kA")
        if max_i_ka <= 0:
            max_i_ka = 1.0
        if psse_sequential:
            stat = _i(fields, 23, 1) if len(fields) > 23 and _s(fields, 23) else 1
        else:
            stat = _i(fields, 11, 1) if len(fields) > 11 and _s(fields, 11) else 1
        lines_out.append(
            Line(
                id=_unique_id(f"line-{raw_i}-{raw_j}-{ckt}", used_ids),
                name=f"Line {raw_i}-{raw_j} {ckt_raw}".strip(),
                from_bus=from_bus,
                to_bus=to_bus,
                length_km=length_km,
                r_ohm_per_km=r_ohm_per_km,
                x_ohm_per_km=x_ohm_per_km,
                c_nf_per_km=c_nf_per_km,
                max_i_ka=max_i_ka,
                in_service=stat != 0,
            )
        )

    transformers: list[Transformer2W] = []
    transformers3w: list[Transformer3W] = []
    switches: list[Switch] = []
    no_group = False
    trafo_records = data[5]
    pos = 0
    while pos < len(trafo_records):
        winding1 = trafo_records[pos]
        if not winding1 or not winding1[0]:
            pos += 1
            continue
        is_three_winding = _i(winding1, 2) != 0
        record_len = 5 if is_three_winding else 4
        group = trafo_records[pos : pos + record_len]
        if len(group) < record_len:
            warnings.append(
                f"transformer record incomplete ({len(group)} of {record_len} lines); skipped"
            )
            break
        pos += record_len
        raw_i = _bus_token(winding1[0])
        raw_j = _bus_token(_s(winding1, 1))
        if is_three_winding:
            raw_k = _bus_token(_s(winding1, 2))
            bus_ids = (f"bus-{raw_i}", f"bus-{raw_j}", f"bus-{raw_k}")
            if any(bus not in bus_info for bus in bus_ids) or len(set(bus_ids)) != 3:
                warnings.append(f"transformer {raw_i}-{raw_j}-{raw_k}: unknown or repeated bus; three-winding record skipped")
                continue
            if not psse_sequential:
                warnings.append(
                    f"transformer {raw_i}-{raw_j}-{raw_k}: three-winding record skipped "
                    "(only the PSS/E sequential v33+ layout is read for three windings)"
                )
                continue
            t3 = _three_winding_from_raw(group, bus_ids, bus_info, system_base_mva, warnings, f"{raw_i}-{raw_j}-{raw_k}")
            vecgrp3 = _s(winding1, 20)
            named3 = _group_3w_in_record_order(vecgrp3, t3) if vecgrp3 else None
            if named3 is not None:
                vg3, tags3 = named3, {}
            else:
                assumed3 = _vector_group_3w(t3["shift_mv_degree"], t3["shift_lv_degree"])
                vg3, tags3 = assumed3["vector_group"], assumed3["tags"]
                if vecgrp3:
                    warnings.append(
                        f"transformer {raw_i}-{raw_j}-{raw_k}: vector group unknown ({vecgrp3!r}); "
                        f"{vg3} assumed from the phase shift"
                    )
                else:
                    no_group = True
            ckt = _sanitize_id_part(_s(winding1, 3), "1")
            t3_id = _unique_id(f"trafo3w-{raw_i}-{raw_j}-{raw_k}-{ckt}", used_ids)
            stat3 = _i(winding1, 11, 1)
            if stat3 in (2, 3, 4):  # one winding out of service: an open breaker on that winding
                switches.append(
                    Switch(
                        id=_unique_id(f"switch-{t3_id}", used_ids),
                        bus=bus_ids[{4: 0, 2: 1, 3: 2}[stat3]],
                        element_type="transformer3w",
                        element=t3_id,
                        closed=False,
                    )
                )
            transformers3w.append(
                Transformer3W(
                    id=t3_id,
                    name=_s(winding1, 10) or f"Transformer {raw_i}-{raw_j}-{raw_k}",
                    hv_bus=bus_ids[0],
                    mv_bus=bus_ids[1],
                    lv_bus=bus_ids[2],
                    in_service=stat3 != 0,
                    vector_group=vg3,
                    tags=tags3,
                    **t3,
                )
            )
            continue
        winding1, winding2, _winding3, impedance = group
        if psse_sequential:
            impedance = group[1]
            winding2 = group[3]
        bus_i = f"bus-{raw_i}"
        bus_j = f"bus-{raw_j}"
        if bus_i not in bus_info or bus_j not in bus_info:
            warnings.append(f"transformer {raw_i}-{raw_j} skipped: unknown bus")
            continue
        if bus_i == bus_j:
            warnings.append(f"transformer {raw_i}-{raw_j} skipped: connects a bus to itself")
            continue
        r1_2 = _f(impedance, 0)
        x1_2 = _f(impedance, 1)
        sbase1_2 = _f(impedance, 2)
        if psse_sequential:
            if sbase1_2 > 0:
                sn_mva = sbase1_2
            else:
                sn_mva = 1.0
                warnings.append(
                    f"transformer {raw_i}-{raw_j}: SBASE1_2 missing; sn_mva default 1.0 MVA"
                )
            vk_percent = math.hypot(r1_2, x1_2) * 100.0
            vkr_percent = r1_2 * 100.0
        elif sbase1_2 > 0:
            sn_mva = sbase1_2
            vk_percent = x1_2 * 100.0 / sbase1_2
            vkr_percent = r1_2 * 100.0 / sbase1_2
        else:
            sn_mva = 1.0
            vk_percent = x1_2 * 100.0
            vkr_percent = r1_2 * 100.0
            warnings.append(
                f"transformer {raw_i}-{raw_j}: SBASE1_2 missing; sn_mva default 1.0 MVA"
            )
        if vk_percent <= 0:
            warnings.append(
                f"transformer {raw_i}-{raw_j}: non-positive X1_2; vk_percent default 4.0"
            )
            vk_percent = 4.0
        if vkr_percent < 0:
            warnings.append(f"transformer {raw_i}-{raw_j}: negative R1_2 clamped to 0")
            vkr_percent = 0.0

        hv_is_i = bus_info[bus_j]["vn_kv"] <= bus_info[bus_i]["vn_kv"]
        if hv_is_i:
            hv_bus, lv_bus = bus_i, bus_j
        else:
            hv_bus, lv_bus = bus_j, bus_i
        vn_hv_kv = bus_info[hv_bus]["vn_kv"]
        vn_lv_kv = bus_info[lv_bus]["vn_kv"]

        if psse_sequential:
            cw = _i(winding1, 4, 1)
            windv1 = _f(group[2], 0, 1.0)
            nomv1 = _f(group[2], 1)
            windv2 = _f(group[3], 0, 1.0)
            nomv2 = _f(group[3], 1)
            if cw == 2:
                v1 = windv1 / (nomv1 if nomv1 > 0 else bus_info[bus_i]["vn_kv"])
                v2 = windv2 / (nomv2 if nomv2 > 0 else bus_info[bus_j]["vn_kv"])
            else:
                v1 = windv1 / nomv1 if nomv1 > 0 else windv1
                v2 = windv2 / nomv2 if nomv2 > 0 else windv2
            tap_ratio = (v1 / v2 if v2 > 0 else v1) if hv_is_i else (v2 / v1 if v1 > 0 else v2)
            if abs(tap_ratio - 1.0) > 1e-9 and tap_ratio > 1.0:
                tap_pos = 1
                tap_step_percent = (tap_ratio - 1.0) * 100.0
            elif abs(tap_ratio - 1.0) > 1e-9 and tap_ratio < 1.0:
                tap_pos = -1
                tap_step_percent = (1.0 - tap_ratio) * 100.0
            else:
                tap_pos = 0
                tap_step_percent = 0.0
            if nomv1 > 0 or nomv2 > 0:
                hv_nomv = nomv1 if hv_is_i else nomv2
                lv_nomv = nomv2 if hv_is_i else nomv1
                if hv_nomv > 0:
                    vn_hv_kv = hv_nomv
                if lv_nomv > 0:
                    vn_lv_kv = lv_nomv
            # ANG1 is how far winding 1 leads; the model wants the lead of the HV side.
            shift_degree = (_f(group[2], 2) if hv_is_i else -_f(group[2], 2)) % 360.0
            vecgrp = _s(winding1, 20)
            named = _named_vector_group(vecgrp, shift_degree, hv_is_i) if vecgrp else None
            if named is not None:
                vector_group = named
                tags = {}
            else:
                assumed = _vector_group({"shift_degree": shift_degree})
                vector_group, tags = assumed["vector_group"], assumed["tags"]
                if vecgrp:
                    warnings.append(
                        f"transformer {raw_i}-{raw_j}: vector group unknown ({vecgrp!r}); "
                        f"{vector_group} assumed from the phase shift"
                    )
                else:
                    no_group = True
        else:
            tap_ratio = 1.0
            for candidate_fields, candidate_index in ((winding2, 20), (winding1, 21)):
                candidate = _f(candidate_fields, candidate_index)
                if 0.5 <= candidate <= 1.5 and candidate != 0.0:
                    tap_ratio = candidate
                    break
            if tap_ratio != 1.0:
                tap_pos = 1 if tap_ratio > 1.0 else -1
                tap_step_percent = abs(tap_ratio - 1.0) * 100.0
            else:
                tap_pos = 0
                tap_step_percent = 0.0

            vector_token = ""
            for candidate_fields, candidate_index in ((winding1, 20), (impedance, 21), (impedance, 20)):
                token = _s(candidate_fields, candidate_index)
                if token:
                    vector_token = token
                    break
            vector_key = re.sub(r"[^A-Za-z0-9]+", "", vector_token).upper()
            recognised = _KNOWN_VECTOR_GROUPS.get(vector_key)
            if recognised is None and vector_key.startswith("DYN11"):
                recognised = _KNOWN_VECTOR_GROUPS["DYN11"]
            if recognised is None and vector_key.startswith("DYN1"):
                recognised = _KNOWN_VECTOR_GROUPS["DYN1"]
            if recognised is not None:
                vector_group, shift_degree = recognised
                tags = {}
            elif (named := _named_vector_group(vector_token, 0.0, hv_is_i)) and named[-1].isdigit():
                vector_group, tags = named, {}
                shift_degree = 30.0 * int(re.sub(r"\D", "", named))
            else:
                vector_group, shift_degree = "Dyn11", 330.0
                tags = {"vector_group_assumed": "Dyn11"}
                warnings.append(
                    f"transformer {raw_i}-{raw_j}: vector group unknown ({vector_token!r}); using Dyn11"
                )

        ckt = _sanitize_id_part(_s(winding1, 3), "1")
        transformers.append(
            Transformer2W(
                id=_unique_id(f"trafo-{raw_i}-{raw_j}-{ckt}", used_ids),
                name=_s(winding1, 10) or f"Transformer {raw_i}-{raw_j}",
                hv_bus=hv_bus,
                lv_bus=lv_bus,
                sn_mva=sn_mva,
                vn_hv_kv=vn_hv_kv,
                vn_lv_kv=vn_lv_kv,
                vk_percent=vk_percent,
                vkr_percent=vkr_percent,
                vector_group=vector_group,
                shift_degree=shift_degree % 360.0,
                tags=tags,
                tap_pos=tap_pos,
                tap_step_percent=tap_step_percent,
                in_service=_i(winding1, 11, 1) != 0,
            )
        )

    grid_name = name if name is not None else (title[:120] if title else "Imported PSS/E RAW")
    grid = VoltGrid(
        id=_sanitize_id_part(grid_id, "imported-raw"),
        name=grid_name,
        frequency_hz=frequency_hz,
        sn_mva=system_base_mva,
        buses=buses,
        external_grids=external_grids,
        lines=lines_out,
        transformers=transformers,
        transformers3w=transformers3w,
        loads=loads,
        generators=generators,
        motors=motors,
        shunts=shunts,
        switches=switches,
    )
    if no_group:
        warnings.append(_assumed_group_warning([*transformers, *transformers3w]))
    return grid, {"warnings": warnings, "skipped_sections": skipped}


def load_raw_file(
    path: str | Path,
    grid_id: str | None = None,
    name: str | None = None,
) -> tuple[VoltGrid, dict]:
    file_path = Path(path)
    text = file_path.read_text(encoding="utf-8", errors="replace")
    stem_id = _sanitize_id_part(file_path.stem, "imported-raw")
    return parse_raw_text(text, grid_id=grid_id or stem_id, name=name)


def _three_winding_from_raw(group, bus_ids, bus_info, sbase_sys, warnings, label):
    """Map a PSS/E v33+ three-winding record (5 lines) to Transformer3W fields.

    Winding 1/2/3 become HV/MV/LV in record order (VoltGrid pairs HV-MV, MV-LV,
    HV-LV = PSS/E 1-2, 2-3, 3-1). CZ=1: pu on system base; CZ=2: pu on the pair's
    SBASE; CZ=3: R as load loss in W, X as |Z| pu on SBASE. Winding MVA = RATE1
    of each winding line (else the largest pair base it takes part in).
    CW=1: WINDV in pu of the bus base; CW=2: kV; CW=3: pu of NOMV. Off-nominal
    WINDV (taps) is not kept; ANG1..3 give shift_mv = ANG1-ANG2, shift_lv = ANG1-ANG3.
    """
    head, imp = group[0], group[1]
    wl = (group[2], group[3], group[4])
    cw = _i(head, 4, 1)
    cz = _i(head, 5, 1)
    pair_raw = []
    for off in (0, 3, 6):
        pair_raw.append((_f(imp, off), _f(imp, off + 1), _f(imp, off + 2)))
    rates = [_f(w, 3) for w in wl]
    pair_members = ((0, 1), (1, 2), (0, 2))
    sns = []
    for wi in range(3):
        if rates[wi] > 0:
            sns.append(rates[wi])
        else:
            bases = [pair_raw[pi][2] for pi, mem in enumerate(pair_members) if wi in mem and pair_raw[pi][2] > 0]
            sns.append(max(bases) if bases else sbase_sys)
            warnings.append(f"transformer {label}: winding {wi + 1} RATE1 missing; Sn = {sns[-1]:g} MVA")
    vk, vkr = [], []
    for (r, x, sb), (a, b) in zip(pair_raw, pair_members):
        target = min(sns[a], sns[b])
        if cz == 1:
            r_t, z_t = r * target / sbase_sys, math.hypot(r, x) * target / sbase_sys
        elif cz == 3:
            base = sb if sb > 0 else target
            r_pu = r / (base * 1e6)
            r_t, z_t = r_pu * target / base, abs(x) * target / base
        else:
            base = sb if sb > 0 else target
            r_t, z_t = r * target / base, math.hypot(r, x) * target / base
        z_pct, r_pct = z_t * 100.0, max(r_t, 0.0) * 100.0
        if z_pct <= r_pct:
            warnings.append(f"transformer {label}: pair impedance not above its resistance; vk set to vkr + 0.001 %")
            z_pct = r_pct + 0.001
        vk.append(z_pct)
        vkr.append(r_pct)
    vns, angs = [], []
    for wi, w in enumerate(wl):
        windv, nomv, ang = _f(w, 0, 1.0), _f(w, 1), _f(w, 2)
        bus_kv = bus_info[bus_ids[wi]]["vn_kv"]
        rated = nomv if nomv > 0 else bus_kv
        if cw == 2:
            ratio = windv / rated if rated > 0 else 1.0
        elif cw == 3:
            ratio = windv
        else:
            ratio = windv * bus_kv / rated if rated > 0 else windv
        if abs(ratio - 1.0) > 1e-6:
            warnings.append(f"transformer {label}: winding {wi + 1} off-nominal ratio {ratio:.5f} not kept (nominal used)")
        vns.append(rated)
        angs.append(ang)
    return {
        "sn_hv_mva": sns[0], "sn_mv_mva": sns[1], "sn_lv_mva": sns[2],
        "vn_hv_kv": vns[0], "vn_mv_kv": vns[1], "vn_lv_kv": vns[2],
        "vk_hv_percent": vk[0], "vk_mv_percent": vk[1], "vk_lv_percent": vk[2],
        "vkr_hv_percent": vkr[0], "vkr_mv_percent": vkr[1], "vkr_lv_percent": vkr[2],
        "shift_mv_degree": (angs[0] - angs[1]) % 360.0,
        "shift_lv_degree": (angs[0] - angs[2]) % 360.0,
    }
