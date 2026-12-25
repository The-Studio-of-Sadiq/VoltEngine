"""IEEE Std C37.010 (and C37.13 LV) short-circuit duty solver.

Implements the ANSI/IEEE C37.010 E/X method for three-phase (3ph) and
single-line-to-ground (1ph / SLG) and line-to-line (2ph) faults, plus the IEEE C37.13 low-voltage
variant for buses <= 1.0 kV:

1. **Separate R and X network reductions per duty** (first-cycle momentary
   and interrupting): builds an X-only network (admittances ``1 / X_pu``) and
   an R-only network (conductances ``1 / R_pu``), each preserving transformer
   off-nominal tap ratios and rated winding bases with phase shifts zeroed.
   Equivalent bus X/R is ``X_sep / R_sep`` from the two separate reductions
   (NOT from the complex Thevenin Z). Symmetrical current defaults to ``E / X_sep``
   (standard C37.010 E/X); ``impedance_method="e_over_z"`` evaluates
   ``E / hypot(R_sep, X_sep)`` (matching PSS/E ``ansi_3`` option 4 = 5,
   "R and X considered"), and ``"e_over_z_complex"`` uses complex Ybus ``|Z_th|``.
   Elements with ``R = 0`` default to ``R = X / 40`` (lines, transformers) and
   ``R = X / 80`` (external grids, synchronous generators), matching PSS/E.
2. **First-cycle (momentary) and interrupting networks with C37.010 multipliers**:
   - Synchronous generators: ``1.0 * X''d`` in both momentary and interrupting.
   - Synchronous motors (``Motor(kind="synchronous")``, ``xdss_pu`` required):
     ``1.0 * X''d`` first cycle, ``1.5 * X''d`` interrupting; they count as
     machines (local or remote by the NACD rule below).
   - Induction motors from ``Motor(kind="induction")`` (VoltGrid v1.1):
     ``S = pn_mech / (efficiency * cos_phi)``, ``X'' = 1 / lrc_pu`` on ``S``,
     ``hp`` from ``pn_mech_mw`` (or ``hp_override``), ``X/R = 1 / rx`` when
     ``rx`` is given, else the size default below; same size brackets as below.
   - Induction motors from ``Load(kind="motor")``:
     - ``S = sqrt(P^2 + Q^2)`` (if ``Q == 0``, ``S = |P| / 0.85``; recorded).
     - ``hp`` derived from ``|P_mw| * 1000 * 0.92 / 0.746`` (assuming 0.92
       efficiency and 1 hp = 0.746 kW; or from ``S * 0.85 * 0.92 / 0.746`` if
       ``P == 0``), overridable by ``Load.tags["ansi_hp"]``.
     - ``X'' = 1 / LRC`` on motor base ``S`` with default ``LRC = 6.0``,
       overridable by ``Load.tags["ansi_lrc"]``.
     - Size-based reactance multipliers: ``> 1000 hp`` -> ``1.0`` (1st cyc) /
       ``1.5`` (int); ``50-1000 hp`` -> ``1.2`` / ``3.0``; ``< 50 hp`` ->
       ``1.67`` / neglected.
     - Size-based motor X/R defaults (IEEE Std 141 / C37.010 typical):
       ``< 50 hp`` -> ``5.0``; ``50-250 hp`` -> ``10.0``; ``> 250-1000 hp`` ->
       ``20.0``; ``> 1000 hp`` -> ``30.0``, overridable by
       ``Load.tags["ansi_xr"]``.
   - External grids: remote sources, ``1.0 * Z_Q`` in both networks.
   - Inverter static generators & storages: current-limited shunt equivalent
     (``X = S_base / (k_sc * S_n)``, ``R = 0.05 * X``), treated as remote
     (no AC decrement).
3. **Momentary duty & C37.13 LV variant**:
   - First-cycle symmetrical E/X (and E/Z), ``1.6 * I_sym`` and exact
     half-cycle asymmetrical rms ``I_sym * sqrt(1 + 2 * exp(-2*pi / (X/R)))``,
     crest factors ``2.7x``, ``2.6x`` (C37.010-2016), and exact
     ``sqrt(2) * I_sym * (1 + exp(-pi / (X/R)))``.
   - C37.13 LV (``vn_kv <= 1.0``): unfused LVPCB test ``X/R = 6.6`` (15 % PF)
     peak-based multiplying factor
     ``max(1.0, (1 + exp(-pi / (X/R))) / (1 + exp(-pi / 6.6)))``.
4. **Interrupting duty & NACD**:
   - Multiplying factors from the IEEE C37.010 curves (3ph local, 3ph/SLG remote,
     SLG local; total and symmetrical rating basis) sampled on a dense grid
     (``ansi_mf_curves.py``: contact parting 1.5-8 cycles x X/R 1-130) and
     interpolated bilinearly; clamped at the grid edges. Checked against PSS/E
     at 1,000+ off-grid points (validation case ``ansi_mf_sweep``).
   - Supports ``total`` and ``symmetrical`` breaker rating bases and
     ``local`` / ``remote`` / ``auto`` NACD interpolation
     (``MF = MF_local + NACD * (MF_remote - MF_local)``). A synchronous
     generator is remote when separated by >= 2 transformers or when its
     effective reactance ``X_eff > 1.5 * X''d``, local otherwise.
5. **Single line to ground (1ph / SLG)**:
   - Equivalent impedance ``(2 * X_1 + X_0) / 3`` and ``X/R = (2 * X_1 + X_0) / (2 * R_1 + R_0)``
     from separate R and X positive/zero-sequence networks matching
     ``raw_export.grid_to_seq_text`` conventions (external grid ``X_0 = x0x * X_1``,
     lines ``r0/x0``, transformers by vector group ``YNyn``/``YNd``/``Dyn``,
     generators and motors isolated in zero sequence).
6. **Line-to-line (2ph)**:
   - Negative-sequence network taken equal to the positive sequence (``Z_2 = Z_1``,
     the usual static-network assumption). The faulted-phase current is then
     ``I_LL = sqrt(3)/2 * I_3ph`` for the same prefault voltage and Thevenin
     impedance, so every symmetrical/asymmetrical magnitude (momentary,
     interrupting, 30-cycle delayed, E/X, E/Z and complex-Z paths) is the 3ph
     duty scaled by ``sqrt(3)/2``; ``X/R`` is unchanged and the C37.010
     multiplying factors are the 3ph curves. ``interrupting_r_pu/x_pu`` still
     report the positive-sequence Thevenin pair. PSS/E ``ansi_3`` has no
     line-line output columns (probe-verified on PSS/E 36.7.1: its report is
     fixed 3ph / line-to-ground / double-line-to-ground), so the validation
     anchor is its 3ph duty scaled by ``sqrt(3)/2`` — exact under ``Z_2 = Z_1``.

**What is NOT covered (documented limitations):**
- 30-cycle (time-delayed) network: synchronous generators at ``X'd``
  (``xdp_pu``; ``xdss_pu`` with a message when missing), all motors omitted,
  external grids unchanged; reported as ``delayed_sym_ka`` / ``delayed_xr``.
- Three-winding transformers: the star equivalent of the three pair
  impedances (each on its own smaller winding base) with the star node
  eliminated exactly (Kron reduction) in the R, X and complex networks; taps of
  three-winding transformers are ignored (nominal ratio). They carry no zero
  sequence path in the SLG calculation yet (a message says so).
- Loads (other than ``kind="motor"``), line charging, fixed shunts, and
  transformer phase shifts are zeroed per ANSI C37.010.
"""

from __future__ import annotations

import math
import re
from collections import deque
from dataclasses import dataclass, field, replace
from typing import Literal

import numpy as np

from voltengine.solvers.ansi_mf_curves import MF_CPT_CYCLES, MF_CURVES, MF_XR
from voltengine.solvers.bus_fusion import (
    connected_windings,
    expand_bus_results,
    fuse_buses,
    open_branches,
    open_ends,
    reachable_buses,
)

from voltengine.cgm.models import Load, Motor, VoltGrid

_BASE_MVA = 100.0
_LV_MAX_KV = 1.0
_C3713_TEST_XR = 6.6  # IEEE C37.13 unfused LVPCB test circuit X/R (15% PF)

ImpedanceMethod = Literal["e_over_x", "e_over_z", "e_over_z_complex"]
RatingBasis = Literal["total", "symmetrical"]
DecrementMode = Literal["auto", "local", "remote"]

# ---------------------------------------------------------------------------
# IEEE C37.010 multiplying-factor curves: dense grid (see ansi_mf_curves.py),
# bilinear interpolation in contact parting time (cycles) and X/R.
# ---------------------------------------------------------------------------


def _interp_axis(axis: tuple[float, ...], value: float) -> tuple[int, float]:
    """Index i and weight w so that value ~ axis[i] + w * (axis[i + 1] - axis[i]), clamped."""
    if value <= axis[0]:
        return 0, 0.0
    if value >= axis[-1]:
        return len(axis) - 2, 1.0
    lo, hi = 0, len(axis) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if axis[mid] <= value:
            lo = mid
        else:
            hi = mid
    return lo, (value - axis[lo]) / (axis[lo + 1] - axis[lo])


def _grid_mf(fault: str, decrement: str, basis: str, cpt_cycles: float, xr: float) -> float:
    key = ("3ph", decrement, basis) if decrement == "remote_dc_only" else (fault, decrement, basis)
    rows = MF_CURVES[key]
    if not math.isfinite(xr):
        xr = MF_XR[-1]
    i, wi = _interp_axis(MF_CPT_CYCLES, float(cpt_cycles))
    j, wj = _interp_axis(MF_XR, float(xr))
    r0 = rows[i][j] + wj * (rows[i][j + 1] - rows[i][j])
    r1 = rows[i + 1][j] + wj * (rows[i + 1][j + 1] - rows[i + 1][j])
    return max(1.0, r0 + wi * (r1 - r0))


def ansi_multiplying_factor(
    xr: float,
    contact_parting_cycles: float = 3.0,
    decrement: Literal["remote_dc_only", "local_ac_dc", "remote", "local"] = "local_ac_dc",
    basis: RatingBasis = "total",
    fault: Literal["3ph", "2ph", "1ph"] = "3ph",
    nacd: float | None = None,
) -> float:
    """Return the IEEE C37.010 multiplying factor for ``xr`` and ``contact_parting_cycles``.

    When ``nacd`` is provided (0.0 = 100 % local, 1.0 = 100 % remote), returns
    ``MF_local + nacd * (MF_remote - MF_local)``.
    """
    if xr <= 0.0:
        return 1.0
    if basis not in ("total", "symmetrical"):
        raise ValueError(f"Unsupported ANSI rating basis {basis!r}; expected 'total' or 'symmetrical'.")
    if fault not in ("3ph", "2ph", "1ph"):
        raise ValueError(f"Unsupported ANSI fault type {fault!r}; expected '3ph', '2ph' or '1ph'.")

    # Line-to-line faults use the 3ph multiplying-factor curves (see module docstring).
    eff_fault = "3ph" if fault == "2ph" else fault

    def _remote_mf() -> float:
        return _grid_mf(eff_fault, "remote_dc_only", basis, contact_parting_cycles, xr)

    def _local_mf() -> float:
        return _grid_mf(eff_fault, "local_ac_dc", basis, contact_parting_cycles, xr)

    if nacd is not None:
        w = min(1.0, max(0.0, float(nacd)))
        mf_loc = _local_mf()
        mf_rem = _remote_mf()
        return mf_loc + w * (mf_rem - mf_loc)

    dec_norm = {"remote": "remote_dc_only", "local": "local_ac_dc"}.get(decrement, decrement)
    if dec_norm == "remote_dc_only":
        return _remote_mf()
    if dec_norm == "local_ac_dc":
        return _local_mf()
    raise ValueError(f"Unsupported decrement mode {decrement!r}.")


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AnsiMotorContribution:
    """Derived C37.010 equivalent subtransient model for one induction motor load."""

    load_id: str
    bus: str
    hp: float
    s_mva: float
    lrc: float
    xr: float
    bracket: str
    x_first_cycle_pu: float
    x_interrupting_pu: float | None
    assumptions: tuple[str, ...] = ()


@dataclass(frozen=True)
class AnsiBusResult:
    """Full IEEE C37.010 / C37.13 fault duty summary for a single bus."""

    bus_id: str
    vn_kv: float
    is_lv: bool
    # First-cycle (momentary) duty
    momentary_sym_ka: float
    momentary_ex_ka: float
    momentary_ez_ka: float
    momentary_xr: float
    momentary_r_pu: float
    momentary_x_pu: float
    momentary_asym_1_6_ka: float
    momentary_asym_exact_ka: float
    momentary_peak_2_7_ka: float
    momentary_peak_2_6_ka: float
    momentary_peak_exact_ka: float
    # IEEE C37.13 LV variant (vn_kv <= 1.0)
    lv_c3713_mf: float | None
    lv_c3713_duty_ka: float | None
    # Interrupting duty (3ph or 1ph depending on study fault)
    interrupting_sym_ka: float
    interrupting_ex_ka: float
    interrupting_ez_ka: float
    interrupting_xr: float
    interrupting_r_pu: float
    interrupting_x_pu: float
    nacd: float
    local_generation_fraction: float
    mf_local: float
    mf_remote: float
    multiplying_factor: float
    interrupting_asym_ka: float
    ith_ka: float
    r0_pu: float | None = None
    x0_pu: float | None = None
    # 30-cycle (time-delayed) network, 3ph/2ph only: generators at X'd, motors omitted.
    delayed_sym_ka: float | None = None
    delayed_xr: float | None = None


@dataclass
class AnsiShortCircuitResult:
    """Full IEEE C37.010 short-circuit calculation output."""

    converged: bool
    fault: str
    case: str
    impedance_method: ImpedanceMethod
    basis: RatingBasis
    decrement_mode: DecrementMode
    prefault_voltage_pu: float
    frequency_hz: float
    contact_parting_cycles: float
    contact_parting_s: float
    thermal_time_s: float
    include_motors: bool
    sbase_mva: float = _BASE_MVA
    buses: dict[str, AnsiBusResult] = field(default_factory=dict)
    motors: list[AnsiMotorContribution] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Motor sizing & network helpers
# ---------------------------------------------------------------------------

_EFF_ASSUMED = 0.92
_PF_ASSUMED = 0.85
_HP_KW = 0.746


def _motor_default_xr(hp: float) -> float:
    """IEEE Std 141 / C37.010 typical induction motor X/R by horsepower."""
    if hp < 50.0:
        return 5.0
    if hp <= 250.0:
        return 10.0
    if hp <= 1000.0:
        return 20.0
    return 30.0


def _parse_motor_load(load: Load) -> tuple[AnsiMotorContribution | None, list[str]]:
    assumptions: list[str] = []
    scale = float(load.scaling)
    p_mw = abs(float(load.p_mw)) * scale
    q_mvar = float(load.q_mvar) * scale

    if abs(q_mvar) < 1e-12:
        if p_mw <= 0.0:
            return None, []
        s_mva = p_mw / _PF_ASSUMED
        assumptions.append(
            f"motor {load.id}: Q=0 -> assumed pf={_PF_ASSUMED} (S={s_mva:.4f} MVA)"
        )
    else:
        s_mva = math.hypot(p_mw, abs(q_mvar))
    if s_mva <= 0.0:
        return None, []

    hp_tag = load.tags.get("ansi_hp")
    if hp_tag is not None:
        hp = float(hp_tag)
    elif p_mw > 0.0:
        hp = p_mw * 1000.0 * _EFF_ASSUMED / _HP_KW
        assumptions.append(
            f"motor {load.id}: hp={hp:.1f} derived from P with eff={_EFF_ASSUMED}, 1 hp={_HP_KW} kW"
        )
    else:
        hp = s_mva * 1000.0 * _PF_ASSUMED * _EFF_ASSUMED / _HP_KW
        assumptions.append(
            f"motor {load.id}: hp={hp:.1f} derived from S with pf={_PF_ASSUMED}, eff={_EFF_ASSUMED}"
        )

    lrc_tag = load.tags.get("ansi_lrc")
    lrc = float(lrc_tag) if lrc_tag is not None else 6.0
    if lrc <= 0.0:
        raise ValueError(f"motor {load.id}: invalid ansi_lrc={lrc}")

    xr_tag = load.tags.get("ansi_xr")
    xr = float(xr_tag) if xr_tag is not None else _motor_default_xr(hp)
    if xr <= 0.0:
        raise ValueError(f"motor {load.id}: invalid ansi_xr={xr}")

    x_sub_100 = (1.0 / lrc) * (_BASE_MVA / s_mva)
    if hp > 1000.0:
        bracket = ">1000 hp"
        k1, k_int = 1.0, 1.5
    elif hp >= 50.0:
        bracket = "50-1000 hp"
        k1, k_int = 1.2, 3.0
    else:
        bracket = "<50 hp"
        k1, k_int = 1.67, None

    contrib = AnsiMotorContribution(
        load_id=load.id,
        bus=load.bus,
        hp=hp,
        s_mva=s_mva,
        lrc=lrc,
        xr=xr,
        bracket=bracket,
        x_first_cycle_pu=k1 * x_sub_100,
        x_interrupting_pu=(k_int * x_sub_100) if k_int is not None else None,
        assumptions=tuple(assumptions),
    )
    return contrib, assumptions


def _zero_seq_cc(vector_group: str) -> int:
    """PSS/E zero-seq transformer code: 1=YNyn, 2=YNd, 3=Dyn, 4=isolated."""
    m = re.match(r"^\s*(YN|Y|D|Z|ZN)(yn|y|d|z|zn)", vector_group or "", re.IGNORECASE)
    if not m:
        return 4
    hv, lv = m.group(1), m.group(2)
    hv_g = hv.upper() in ("YN", "ZN")
    lv_g = lv.lower() in ("yn", "zn")
    hv_d = hv.upper() == "D"
    lv_d = lv.lower() == "d"
    if hv_g and lv_g:
        return 1
    if hv_g and lv_d:
        return 2
    if hv_d and lv_g:
        return 3
    return 4


def _trafo_tap_multipliers(trafo, bus_vn: dict[str, float]) -> tuple[float, float]:
    tap_pos = int(trafo.tap_pos or 0) - int(trafo.tap_neutral or 0)
    tap_step = float(trafo.tap_step_percent or 0.0) / 100.0
    tap_mult = max(1.0 + tap_pos * tap_step, 1e-6)
    if (trafo.tap_side or "hv") == "lv":
        t1 = float(trafo.vn_hv_kv) / bus_vn[trafo.hv_bus]
        t2 = (float(trafo.vn_lv_kv) * tap_mult) / bus_vn[trafo.lv_bus]
    else:
        t1 = (float(trafo.vn_hv_kv) * tap_mult) / bus_vn[trafo.hv_bus]
        t2 = float(trafo.vn_lv_kv) / bus_vn[trafo.lv_bus]
    return t1, t2


def _stamp_branch_real(mat: np.ndarray, ia: int, ib: int, val_pu: float, t1: float = 1.0, t2: float = 1.0) -> None:
    if val_pu <= 0.0:
        return
    y = 1.0 / val_pu
    mat[ia, ia] += y / (t1 * t1)
    mat[ib, ib] += y / (t2 * t2)
    mat[ia, ib] -= y / (t1 * t2)
    mat[ib, ia] -= y / (t1 * t2)


def _stamp_branch_cpx(mat: np.ndarray, ia: int, ib: int, z_pu: complex, t1: float = 1.0, t2: float = 1.0) -> None:
    if abs(z_pu) == 0.0:
        return
    y = 1.0 / z_pu
    mat[ia, ia] += y / (t1 * t1)
    mat[ib, ib] += y / (t2 * t2)
    mat[ia, ib] -= y / (t1 * t2)
    mat[ib, ia] -= y / (t1 * t2)


def _stamp_star_kron(mat: np.ndarray, pos: list[int], z_star: list) -> None:
    """Stamp a three-branch star (impedances to an internal node) with the node eliminated.

    Exact for each network separately (R-only, X-only, complex). A star branch
    of zero impedance would make that winding's bus the star node itself; it is
    given 1e-9 pu instead.
    """
    y = [1.0 / (z if abs(z) > 1e-9 else 1e-9) for z in z_star]
    y_sum = y[0] + y[1] + y[2]
    if abs(y_sum) < 1e-15:
        return
    for a in range(3):
        for b in range(3):
            mat[pos[a], pos[b]] += (y[a] if a == b else 0.0) - y[a] * y[b] / y_sum


def _invert_real(mat: np.ndarray) -> np.ndarray:
    try:
        return np.linalg.inv(mat)
    except np.linalg.LinAlgError:
        return np.linalg.pinv(mat)


def _invert_cpx(mat: np.ndarray) -> np.ndarray:
    try:
        return np.linalg.inv(mat)
    except np.linalg.LinAlgError:
        return np.linalg.pinv(mat)


def _motor_s_mva(motor: Motor) -> float:
    """Rated input apparent power of a v1.1 Motor: P_mech / (efficiency * cos_phi)."""
    return float(motor.pn_mech_mw) / (float(motor.efficiency_percent) / 100.0) / float(motor.cos_phi)


def _parse_motor_element(motor: Motor) -> tuple[AnsiMotorContribution | None, list[str]]:
    """C37.010 size-bracket model for an induction ``Motor`` element (VoltGrid v1.1)."""
    assumptions: list[str] = []
    s_mva = _motor_s_mva(motor)
    if motor.hp_override is not None:
        hp = float(motor.hp_override)
    else:
        hp = float(motor.pn_mech_mw) * 1000.0 / _HP_KW
    lrc = float(motor.lrc_pu)
    if motor.rx is not None and motor.rx > 0.0:
        xr = 1.0 / float(motor.rx)
    else:
        xr = _motor_default_xr(hp)
        assumptions.append(f"motor {motor.id}: X/R={xr:g} default for {hp:.0f} hp (rx not given)")
    x_sub_100 = (1.0 / lrc) * (_BASE_MVA / s_mva)
    if hp > 1000.0:
        bracket, k1, k_int = ">1000 hp", 1.0, 1.5
    elif hp >= 50.0:
        bracket, k1, k_int = "50-1000 hp", 1.2, 3.0
    else:
        bracket, k1, k_int = "<50 hp", 1.67, None
    return (
        AnsiMotorContribution(
            load_id=motor.id,
            bus=motor.bus,
            hp=hp,
            s_mva=s_mva,
            lrc=lrc,
            xr=xr,
            bracket=bracket,
            x_first_cycle_pu=k1 * x_sub_100,
            x_interrupting_pu=(k_int * x_sub_100) if k_int is not None else None,
            assumptions=tuple(assumptions),
        ),
        assumptions,
    )


def _min_trafo_distances(
    bus_ids: list[str],
    grid: VoltGrid,
    opened: set[tuple[str, str]],
    source_bus: str,
) -> dict[str, int]:
    """0-1 BFS distance counting minimum transformer crossings from ``source_bus``."""
    ends = open_ends(grid)
    adj: dict[str, list[tuple[str, int]]] = {bid: [] for bid in bus_ids}
    for line in grid.lines:
        if line.in_service and ("line", line.id) not in opened:
            if line.from_bus in adj and line.to_bus in adj:
                adj[line.from_bus].append((line.to_bus, 0))
                adj[line.to_bus].append((line.from_bus, 0))
    for trafo in grid.transformers:
        if trafo.in_service and ("transformer", trafo.id) not in opened:
            if trafo.hv_bus in adj and trafo.lv_bus in adj:
                adj[trafo.hv_bus].append((trafo.lv_bus, 1))
                adj[trafo.lv_bus].append((trafo.hv_bus, 1))
    for t3 in grid.transformers3w:
        if not t3.in_service:
            continue
        active = [b for b in connected_windings(t3, ends) if b in adj]
        for idx_a, a in enumerate(active):
            for b in active[idx_a + 1:]:
                adj[a].append((b, 1))
                adj[b].append((a, 1))

    dist: dict[str, int] = {source_bus: 0}
    dq: deque[str] = deque([source_bus])
    while dq:
        u = dq.popleft()
        du = dist[u]
        for v, cost in adj.get(u, ()):
            nd = du + cost
            if nd < dist.get(v, 10**9):
                dist[v] = nd
                if cost == 0:
                    dq.appendleft(v)
                else:
                    dq.append(v)
    return dist


@dataclass
class _DutyNetworks:
    bus_ids: list[str]
    vn_kv: dict[str, float]
    r_bus: np.ndarray
    x_bus: np.ndarray
    z_bus_cpx: np.ndarray | None
    sources: list[tuple[str, str, float]]  # (bus_id, kind, x_pu)


def _build_duty_networks(
    grid: VoltGrid,
    case: str,
    keep_bus_ids: list[str],
    motors: list[AnsiMotorContribution],
    duty: Literal["first_cycle", "interrupting", "time_delayed"],
    branch_xr_default: float,
    machine_xr_default: float,
    need_cpx: bool,
) -> _DutyNetworks:
    """Build and invert separate R-only, X-only (and optional complex) Ybus matrices."""
    n = len(keep_bus_ids)
    idx = {bid: i for i, bid in enumerate(keep_bus_ids)}
    vn = {b.id: float(b.vn_kv) for b in grid.buses if b.in_service}
    opened = open_branches(grid)
    ends = open_ends(grid)

    gr = np.zeros((n, n), dtype=float)
    bx = np.zeros((n, n), dtype=float)
    yc = np.zeros((n, n), dtype=complex) if need_cpx else None

    for line in grid.lines:
        if not line.in_service or ("line", line.id) in opened:
            continue
        if line.from_bus not in idx or line.to_bus not in idx:
            continue
        par = max(int(line.parallel or 1), 1)
        zbase = vn[line.from_bus] ** 2 / _BASE_MVA
        r_pu = float(line.r_ohm_per_km) * float(line.length_km) / zbase / par
        x_pu = float(line.x_ohm_per_km) * float(line.length_km) / zbase / par
        if r_pu <= 0.0 and x_pu > 0.0 and branch_xr_default > 0.0:
            r_pu = x_pu / branch_xr_default
        if x_pu <= 0.0 and r_pu > 0.0:
            x_pu = 1e-9
        ia, ib = idx[line.from_bus], idx[line.to_bus]
        _stamp_branch_real(gr, ia, ib, r_pu)
        _stamp_branch_real(bx, ia, ib, x_pu)
        if yc is not None:
            _stamp_branch_cpx(yc, ia, ib, complex(r_pu, x_pu))

    for trafo in grid.transformers:
        if not trafo.in_service or ("transformer", trafo.id) in opened:
            continue
        if trafo.hv_bus not in idx or trafo.lv_bus not in idx:
            continue
        par = max(int(trafo.parallel or 1), 1)
        scale = _BASE_MVA / float(trafo.sn_mva) / par
        r_pu = (float(trafo.vkr_percent) / 100.0) * scale
        x_pu = (math.sqrt(max(float(trafo.vk_percent) ** 2 - float(trafo.vkr_percent) ** 2, 0.0)) / 100.0) * scale
        if r_pu <= 0.0 and x_pu > 0.0 and branch_xr_default > 0.0:
            r_pu = x_pu / branch_xr_default
        if x_pu <= 0.0 and r_pu > 0.0:
            x_pu = 1e-9
        t1, t2 = _trafo_tap_multipliers(trafo, vn)
        ia, ib = idx[trafo.hv_bus], idx[trafo.lv_bus]
        _stamp_branch_real(gr, ia, ib, r_pu, t1=t1, t2=t2)
        _stamp_branch_real(bx, ia, ib, x_pu, t1=t1, t2=t2)
        if yc is not None:
            _stamp_branch_cpx(yc, ia, ib, complex(r_pu, x_pu), t1=t1, t2=t2)

    # Three-winding transformers are represented as the standard star network.
    # Pair impedances are converted from each pair's smaller-winding MVA base
    # to the common system base before Z_h=(Z_hm+Z_hl-Z_ml)/2, etc.
    for trafo in grid.transformers3w:
        if not trafo.in_service:
            continue
        buses = (trafo.hv_bus, trafo.mv_bus, trafo.lv_bus)
        connected = connected_windings(trafo, ends)
        closed_idx = [k for k in range(3) if buses[k] in connected and buses[k] in idx]
        if len(closed_idx) < 2:
            continue
        ratings = (trafo.sn_hv_mva, trafo.sn_mv_mva, trafo.sn_lv_mva)
        pairs = (
            (0, 1, trafo.vkr_hv_percent, trafo.vk_hv_percent),
            (1, 2, trafo.vkr_mv_percent, trafo.vk_mv_percent),
            (0, 2, trafo.vkr_lv_percent, trafo.vk_lv_percent),
        )
        z_pairs: dict[tuple[int, int], complex] = {}
        for a, b, r_pct, z_pct in pairs:
            pair_base = min(float(ratings[a]), float(ratings[b]))
            scale = _BASE_MVA / pair_base
            r = float(r_pct) / 100.0 * scale
            x = math.sqrt(max(float(z_pct) ** 2 - float(r_pct) ** 2, 0.0)) / 100.0 * scale
            z_pairs[(a, b)] = complex(r, x)
        if len(closed_idx) == 2:
            p, q = closed_idx[0], closed_idx[1]
            zp = z_pairs[(p, q)]
            r_pq, x_pq = zp.real, zp.imag
            if r_pq <= 0.0 and x_pq > 0.0 and branch_xr_default > 0.0:
                r_pq = x_pq / branch_xr_default
            if x_pq <= 0.0 and r_pq > 0.0:
                x_pq = 1e-9
            ia, ib = idx[buses[p]], idx[buses[q]]
            _stamp_branch_real(gr, ia, ib, r_pq)
            _stamp_branch_real(bx, ia, ib, x_pq)
            if yc is not None:
                _stamp_branch_cpx(yc, ia, ib, complex(r_pq, x_pq))
            continue
        z_h = (z_pairs[(0, 1)] + z_pairs[(0, 2)] - z_pairs[(1, 2)]) / 2.0
        z_m = (z_pairs[(0, 1)] + z_pairs[(1, 2)] - z_pairs[(0, 2)]) / 2.0
        z_l = (z_pairs[(0, 2)] + z_pairs[(1, 2)] - z_pairs[(0, 1)]) / 2.0
        star = []
        for z in (z_h, z_m, z_l):
            r_s, x_s = z.real, z.imag
            if r_s <= 0.0 and x_s > 0.0 and branch_xr_default > 0.0:
                r_s = x_s / branch_xr_default
            star.append((r_s, x_s))
        pos3 = [idx[b] for b in buses]
        # Eliminate the star node exactly: Y_ij = y_i*delta_ij - y_i*y_j / sum(y).
        _stamp_star_kron(gr, pos3, [r for r, _ in star])
        _stamp_star_kron(bx, pos3, [x for _, x in star])
        if yc is not None:
            _stamp_star_kron(yc, pos3, [complex(r, x) for r, x in star])

    sources: list[tuple[str, str, float]] = []

    def add_shunt_source(bus_id: str, kind: str, r_pu: float, x_pu: float) -> None:
        if bus_id not in idx or x_pu <= 0.0:
            return
        ia = idx[bus_id]
        if r_pu > 0.0:
            gr[ia, ia] += 1.0 / r_pu
        bx[ia, ia] += 1.0 / x_pu
        if yc is not None:
            yc[ia, ia] += 1.0 / complex(r_pu, x_pu)
        sources.append((bus_id, kind, x_pu))

    for ext in grid.external_grids:
        if not ext.in_service or ext.bus not in idx:
            continue
        s_sc = ext.s_sc_max_mva if case == "max" else ext.s_sc_min_mva
        if s_sc is None:
            continue
        rx = ext.rx_max if case == "max" else ext.rx_min
        if rx is None or rx <= 0.0:
            x_pu = _BASE_MVA / float(s_sc)
            r_pu = x_pu / machine_xr_default if machine_xr_default > 0.0 else 0.0
        else:
            z_mag = _BASE_MVA / float(s_sc)
            x_pu = z_mag / math.sqrt(1.0 + float(rx) * float(rx))
            r_pu = float(rx) * x_pu
        add_shunt_source(ext.bus, "remote", r_pu, x_pu)

    for gen in grid.generators:
        if not gen.in_service or gen.bus not in idx or gen.xdss_pu is None:
            continue
        # C37.010: 1.0 * X''d in the first-cycle and interrupting networks;
        # the 30-cycle (time-delayed) network uses X'd (X''d when X'd is missing).
        x_machine = float(gen.xdss_pu)
        if duty == "time_delayed" and gen.xdp_pu is not None:
            x_machine = float(gen.xdp_pu)
        x_pu = x_machine * _BASE_MVA / float(gen.sn_mva)
        vn_g = float(gen.vn_kv) if gen.vn_kv is not None else vn[gen.bus]
        if gen.rdss_ohm and gen.rdss_ohm > 0.0:
            r_pu = float(gen.rdss_ohm) * _BASE_MVA / (vn_g * vn_g)
        else:
            r_pu = x_pu / machine_xr_default if machine_xr_default > 0.0 else 0.0
        add_shunt_source(gen.bus, "machine", r_pu, x_pu)

    # Synchronous motors (v1.1): 1.0 X''d first cycle, 1.5 X''d interrupting,
    # omitted from the 30-cycle network. They are machines for the NACD rule.
    for smotor in grid.motors:
        if (
            duty == "time_delayed"
            or not smotor.in_service
            or smotor.kind != "synchronous"
            or smotor.bus not in idx
            or smotor.xdss_pu is None
        ):
            continue
        s_rated = _motor_s_mva(smotor)
        mult = 1.0 if duty == "first_cycle" else 1.5
        x_pu = mult * float(smotor.xdss_pu) * _BASE_MVA / s_rated
        if smotor.rx is not None and smotor.rx > 0.0:
            r_pu = x_pu * float(smotor.rx)
        else:
            r_pu = x_pu / machine_xr_default if machine_xr_default > 0.0 else 0.0
        add_shunt_source(smotor.bus, "machine", r_pu, x_pu)

    for sgen in grid.static_generators:
        if not sgen.in_service or sgen.bus not in idx or not sgen.sn_mva:
            continue
        x_pu = _BASE_MVA / (float(sgen.k_sc) * float(sgen.sn_mva))
        add_shunt_source(sgen.bus, "inverter", 0.05 * x_pu, x_pu)

    for storage in grid.storages:
        if not storage.in_service or storage.bus not in idx or not storage.sn_mva:
            continue
        x_pu = _BASE_MVA / (1.2 * float(storage.sn_mva))
        add_shunt_source(storage.bus, "inverter", 0.05 * x_pu, x_pu)

    for motor in motors:
        if duty == "time_delayed":
            break  # induction motors have decayed by 30 cycles
        x_pu = motor.x_first_cycle_pu if duty == "first_cycle" else motor.x_interrupting_pu
        if x_pu is None or motor.bus not in idx:
            continue
        r_pu = x_pu / motor.xr
        add_shunt_source(motor.bus, "motor", r_pu, x_pu)

    r_bus = _invert_real(gr)
    x_bus = _invert_real(bx)
    z_cpx = _invert_cpx(yc) if yc is not None else None
    return _DutyNetworks(
        bus_ids=keep_bus_ids,
        vn_kv=vn,
        r_bus=r_bus,
        x_bus=x_bus,
        z_bus_cpx=z_cpx,
        sources=sources,
    )


def _build_zero_seq_networks(
    grid: VoltGrid,
    case: str,
    keep_bus_ids: list[str],
    branch_xr_default: float,
    machine_xr_default: float,
) -> tuple[dict[str, tuple[float, float]], set[str]]:
    """Build separate zero-seq R0 and X0 reductions matching raw_export.grid_to_seq_text.

    Returns ``(bus_id -> (r0_pu, x0_pu), grounded_reachable_bus_ids)``. Buses
    outside ``grounded_reachable_bus_ids`` are ungrounded in zero sequence and
    yield 0 SLG fault current.
    """
    n = len(keep_bus_ids)
    idx = {bid: i for i, bid in enumerate(keep_bus_ids)}
    vn = {b.id: float(b.vn_kv) for b in grid.buses if b.in_service}
    opened = open_branches(grid)

    gr0 = np.zeros((n, n), dtype=float)
    bx0 = np.zeros((n, n), dtype=float)
    z0_adj: dict[str, set[str]] = {bid: set() for bid in keep_bus_ids}
    grounded_roots: set[str] = set()

    for line in grid.lines:
        if not line.in_service or ("line", line.id) in opened:
            continue
        if line.from_bus not in idx or line.to_bus not in idx:
            continue
        par = max(int(line.parallel or 1), 1)
        zbase = vn[line.from_bus] ** 2 / _BASE_MVA
        r0_ohm = line.r0_ohm_per_km if line.r0_ohm_per_km is not None else line.r_ohm_per_km
        x0_ohm = line.x0_ohm_per_km if line.x0_ohm_per_km is not None else line.x_ohm_per_km
        r0 = float(r0_ohm) * float(line.length_km) / zbase / par
        x0 = float(x0_ohm) * float(line.length_km) / zbase / par
        if r0 <= 0.0 and x0 > 0.0 and branch_xr_default > 0.0:
            r0 = x0 / branch_xr_default
        if x0 <= 0.0 and r0 > 0.0:
            x0 = 1e-9
        if x0 > 0.0:
            ia, ib = idx[line.from_bus], idx[line.to_bus]
            _stamp_branch_real(gr0, ia, ib, r0)
            _stamp_branch_real(bx0, ia, ib, x0)
            z0_adj[line.from_bus].add(line.to_bus)
            z0_adj[line.to_bus].add(line.from_bus)

    for trafo in grid.transformers:
        if not trafo.in_service or ("transformer", trafo.id) in opened:
            continue
        if trafo.hv_bus not in idx or trafo.lv_bus not in idx:
            continue
        par = max(int(trafo.parallel or 1), 1)
        scale = _BASE_MVA / float(trafo.sn_mva) / par
        vk0 = float(trafo.vk0_percent if trafo.vk0_percent is not None else trafo.vk_percent)
        vkr0 = float(trafo.vkr0_percent if trafo.vkr0_percent is not None else trafo.vkr_percent)
        r0 = (vkr0 / 100.0) * scale
        x0 = (math.sqrt(max(vk0 * vk0 - vkr0 * vkr0, 0.0)) / 100.0) * scale
        if r0 <= 0.0 and x0 > 0.0 and branch_xr_default > 0.0:
            r0 = x0 / branch_xr_default
        if x0 <= 0.0 and r0 > 0.0:
            x0 = 1e-9
        t1, t2 = _trafo_tap_multipliers(trafo, vn)
        ia, ib = idx[trafo.hv_bus], idx[trafo.lv_bus]
        cc = _zero_seq_cc(trafo.vector_group or "Dyn11")
        if cc == 1 and x0 > 0.0:  # YNyn: series Z0 path
            _stamp_branch_real(gr0, ia, ib, r0, t1=t1, t2=t2)
            _stamp_branch_real(bx0, ia, ib, x0, t1=t1, t2=t2)
            z0_adj[trafo.hv_bus].add(trafo.lv_bus)
            z0_adj[trafo.lv_bus].add(trafo.hv_bus)
        elif cc == 2 and x0 > 0.0:  # YNd: shunt to ground on HV
            if r0 > 0.0:
                gr0[ia, ia] += (1.0 / r0) / (t1 * t1)
            bx0[ia, ia] += (1.0 / x0) / (t1 * t1)
            grounded_roots.add(trafo.hv_bus)
        elif cc == 3 and x0 > 0.0:  # Dyn: shunt to ground on LV
            if r0 > 0.0:
                gr0[ib, ib] += (1.0 / r0) / (t2 * t2)
            bx0[ib, ib] += (1.0 / x0) / (t2 * t2)
            grounded_roots.add(trafo.lv_bus)

    for ext in grid.external_grids:
        if not ext.in_service or ext.bus not in idx:
            continue
        s_sc = ext.s_sc_max_mva if case == "max" else ext.s_sc_min_mva
        if s_sc is None:
            continue
        rx = ext.rx_max if case == "max" else ext.rx_min
        if rx is None or rx <= 0.0:
            x1 = _BASE_MVA / float(s_sc)
            rx_eff = 1.0 / machine_xr_default if machine_xr_default > 0.0 else 0.0
        else:
            z_mag = _BASE_MVA / float(s_sc)
            x1 = z_mag / math.sqrt(1.0 + float(rx) * float(rx))
            rx_eff = float(rx)
        x0 = x1 * float(ext.x0x_max if ext.x0x_max is not None else 1.0)
        r0x0 = float(ext.r0x0_max) if ext.r0x0_max is not None else rx_eff
        r0 = x0 * r0x0
        if r0 <= 0.0 and x0 > 0.0 and machine_xr_default > 0.0:
            r0 = x0 / machine_xr_default
        if x0 > 0.0:
            ia = idx[ext.bus]
            if r0 > 0.0:
                gr0[ia, ia] += 1.0 / r0
            bx0[ia, ia] += 1.0 / x0
            grounded_roots.add(ext.bus)

    # Generators, induction motors, inverters, and storages are isolated in Z0.
    z0_reachable = set(grounded_roots)
    frontier = list(grounded_roots)
    while frontier:
        u = frontier.pop()
        for v in z0_adj.get(u, ()):
            if v not in z0_reachable:
                z0_reachable.add(v)
                frontier.append(v)

    z0_map: dict[str, tuple[float, float]] = {}
    z0_keep = [i for i, bid in enumerate(keep_bus_ids) if bid in z0_reachable]
    if z0_keep:
        r0_inv = _invert_real(gr0[np.ix_(z0_keep, z0_keep)])
        x0_inv = _invert_real(bx0[np.ix_(z0_keep, z0_keep)])
        for pos, row in enumerate(z0_keep):
            z0_map[keep_bus_ids[row]] = (float(r0_inv[pos, pos]), float(x0_inv[pos, pos]))
    return z0_map, z0_reachable


def _source_buses_and_reachable(grid: VoltGrid, case: str, include_motors: bool, motors: list[AnsiMotorContribution]) -> tuple[list[str], set[str], list[str]]:
    """Return active bus ids, reachable bus ids from any in-service source, and missing-data errors."""
    buses = [b for b in grid.buses if b.in_service]
    bus_ids = [b.id for b in buses]
    bus_set = set(bus_ids)
    errors: list[str] = []
    source_buses: set[str] = set()

    for ext in grid.external_grids:
        if not ext.in_service or ext.bus not in bus_set:
            continue
        s_sc = ext.s_sc_max_mva if case == "max" else ext.s_sc_min_mva
        if s_sc is None:
            errors.append(
                f"External grid {ext.id} has no {'s_sc_max_mva' if case == 'max' else 's_sc_min_mva'}."
            )
            continue
        source_buses.add(ext.bus)

    for gen in grid.generators:
        if gen.in_service and gen.bus in bus_set and gen.xdss_pu is not None:
            source_buses.add(gen.bus)
    if include_motors:
        for smotor in grid.motors:
            if smotor.in_service and smotor.kind == "synchronous" and smotor.bus in bus_set and smotor.xdss_pu is not None:
                source_buses.add(smotor.bus)
    for sgen in grid.static_generators:
        if sgen.in_service and sgen.bus in bus_set and sgen.sn_mva:
            source_buses.add(sgen.bus)
    for st in grid.storages:
        if st.in_service and st.bus in bus_set and st.sn_mva:
            source_buses.add(st.bus)
    if include_motors:
        for motor in motors:
            if motor.bus in bus_set:
                source_buses.add(motor.bus)

    if not source_buses:
        return bus_ids, set(), errors

    seen = reachable_buses(grid, source_buses)
    return bus_ids, seen, errors


def _compute_nacd(
    bus_pos: int,
    bus_id: str,
    net_int: _DutyNetworks,
    trafo_dists_by_bus: dict[str, dict[str, int]],
) -> float:
    """Compute NACD (remote share of fault current) at ``bus_id`` in the interrupting X network.

    A synchronous generator at ``src_bus`` is remote when min-transformer crossings
    >= 2 OR effective reactance ``X_eff = X_bus[i,i] * x_gen / X_bus[src,i] > 1.5 * x_gen``;
    otherwise local. External grids, inverters, and induction motors (whose AC decay is
    already accounted for by C37.010 1.5x/3.0x reactance multipliers) are remote.
    """
    idx = {bid: i for i, bid in enumerate(net_int.bus_ids)}
    x_ii = float(net_int.x_bus[bus_pos, bus_pos])
    if x_ii <= 0.0:
        return 1.0

    local_w = 0.0
    remote_w = 0.0
    for src_bus, kind, x_src in net_int.sources:
        src_pos = idx.get(src_bus)
        if src_pos is None or x_src <= 0.0:
            continue
        x_ki = float(net_int.x_bus[src_pos, bus_pos])
        share = max(0.0, x_ki / x_src)
        if share == 0.0:
            continue
        if kind != "machine":
            remote_w += share
            continue
        n_trafos = trafo_dists_by_bus[src_bus].get(bus_id, 10**9)
        x_eff = (x_ii * x_src / x_ki) if x_ki > 1e-15 else float("inf")
        if n_trafos >= 2 or x_eff > 1.5 * x_src:
            remote_w += share
        else:
            local_w += share

    total = local_w + remote_w
    if total <= 0.0:
        return 1.0
    return min(1.0, max(0.0, remote_w / total))


# ---------------------------------------------------------------------------
# Main public solver entry point
# ---------------------------------------------------------------------------


def run_c37010_short_circuit(
    grid: VoltGrid,
    *,
    fault: Literal["3ph", "2ph", "1ph"] = "3ph",
    case: Literal["max", "min"] = "max",
    prefault_voltage_pu: float = 1.0,
    contact_parting_cycles: float | None = 3.0,
    contact_parting_s: float | None = None,
    thermal_time_s: float = 1.0,
    impedance_method: ImpedanceMethod = "e_over_x",
    basis: RatingBasis = "total",
    decrement_mode: DecrementMode = "auto",
    include_motors: bool = True,
    branch_xr_default: float = 40.0,
    machine_xr_default: float = 80.0,
) -> AnsiShortCircuitResult:
    """Solve IEEE Std C37.010 (and C37.13 LV) short-circuit duties on ``grid``."""
    fusion = fuse_buses(grid)
    work_grid = fusion.reduced_grid
    orig_motor_bus = {
        **{ld.id: ld.bus for ld in grid.loads},
        **{m.id: m.bus for m in grid.motors},
    }

    freq = float(work_grid.frequency_hz)
    if contact_parting_s is not None:
        cpt_s = float(contact_parting_s)
        cpt_cyc = cpt_s * freq
    else:
        cpt_cyc = float(contact_parting_cycles if contact_parting_cycles is not None else 3.0)
        cpt_s = cpt_cyc / freq

    result = AnsiShortCircuitResult(
        converged=False,
        fault=fault,
        case=case,
        impedance_method=impedance_method,
        basis=basis,
        decrement_mode=decrement_mode,
        prefault_voltage_pu=float(prefault_voltage_pu),
        frequency_hz=freq,
        contact_parting_cycles=cpt_cyc,
        contact_parting_s=cpt_s,
        thermal_time_s=float(thermal_time_s),
        include_motors=bool(include_motors),
    )

    if fault not in ("3ph", "2ph", "1ph"):
        result.messages.append(
            f"ANSI C37.010 supports '3ph', '2ph' and '1ph' faults only (requested fault={fault!r})."
        )
        return result

    motors: list[AnsiMotorContribution] = []
    if include_motors:
        for load in work_grid.loads:
            if not load.in_service or load.kind != "motor":
                continue
            contrib, m_assumptions = _parse_motor_load(load)
            if contrib is not None:
                motors.append(contrib)
                result.motors.append(
                    replace(contrib, bus=orig_motor_bus.get(contrib.load_id, contrib.bus))
                )
                result.assumptions.extend(m_assumptions)
        for motor_el in work_grid.motors:
            if not motor_el.in_service or motor_el.kind != "induction":
                continue
            contrib, m_assumptions = _parse_motor_element(motor_el)
            if contrib is not None:
                motors.append(contrib)
                result.motors.append(
                    replace(contrib, bus=orig_motor_bus.get(contrib.load_id, contrib.bus))
                )
                result.assumptions.extend(m_assumptions)
        for smotor in work_grid.motors:
            if smotor.in_service and smotor.kind == "synchronous" and smotor.xdss_pu is None:
                result.messages.append(f"Synchronous motor {smotor.id} has no xdss_pu: left out of the ANSI networks.")

    bus_ids, reachable, errors = _source_buses_and_reachable(work_grid, case, include_motors, motors)
    if errors:
        result.messages.extend(errors)
    unrated = [
        (u.name or "").strip() or u.id
        for u in (*work_grid.static_generators, *work_grid.storages)
        if u.in_service and not u.sn_mva and u.bus in (reachable or bus_ids)
    ]
    if unrated:
        result.messages.append(
            f"Left out of the fault current because the rated power is missing: {', '.join(unrated)}. "
            "The real fault current is higher. Enter the rated power."
        )
    if not reachable:
        result.messages.append(
            "ANSI short-circuit calculation requires an in-service source "
            "(external grid with short-circuit power, synchronous generator "
            "with x''d, motor load, or inverter with sn_mva)."
        )
        return result

    keep = [bid for bid in bus_ids if bid in reachable]
    isolated_reps = set(bus_ids) - reachable
    if fusion.merged_switch_count > 0:
        isolated = sorted(
            b.id
            for b in grid.buses
            if b.in_service and fusion.bus_map[b.id] in isolated_reps
        )
    else:
        isolated = sorted(isolated_reps)
    if isolated:
        result.messages.append(f"Buses without a source path (no ANSI fault duty): {isolated}")
    if not keep:
        return result

    need_cpx = impedance_method == "e_over_z_complex"
    net_first = _build_duty_networks(
        work_grid, case, keep, motors, "first_cycle", branch_xr_default, machine_xr_default, need_cpx
    )
    net_int = _build_duty_networks(
        work_grid, case, keep, motors, "interrupting", branch_xr_default, machine_xr_default, need_cpx
    )

    net_delayed = None
    if fault in ("3ph", "2ph"):
        net_delayed = _build_duty_networks(
            work_grid, case, keep, motors, "time_delayed", branch_xr_default, machine_xr_default, need_cpx
        )
        no_xdp = [g.id for g in work_grid.generators if g.in_service and g.xdss_pu is not None and g.xdp_pu is None]
        if no_xdp:
            result.messages.append(
                f"30-cycle network: generators without xdp_pu use x''d (understates the decay): {no_xdp}"
            )
    if work_grid.transformers3w and fault == "1ph":
        result.messages.append(
            "Three-winding transformers carry no zero-sequence path in the ANSI SLG calculation yet."
        )

    z0_map: dict[str, tuple[float, float]] = {}
    z0_reachable: set[str] = set()
    if fault == "1ph":
        z0_map, z0_reachable = _build_zero_seq_networks(
            work_grid, case, keep, branch_xr_default, machine_xr_default
        )

    opened = open_branches(work_grid)
    if fault == "1ph":
        keep_set = set(keep)
        assumed_trafos = [
            t for t in work_grid.transformers
            if t.in_service
            and ("transformer", t.id) not in opened
            and t.hv_bus in keep_set
            and t.tags.get("vector_group_assumed") == t.vector_group
        ]
        if assumed_trafos:
            names = ", ".join(t.name or t.id for t in assumed_trafos)
            result.messages.append(
                "The imported file gives no vector group for these transformers, so one that fits "
                f"their phase shift was assumed. The real one can change this result. Enter it in the transformer editor: {names}."
            )
    machine_buses = {src_bus for src_bus, kind, _ in net_int.sources if kind == "machine"}
    trafo_dists = {
        mb: _min_trafo_distances(keep, work_grid, opened, mb) for mb in machine_buses
    }

    e_pu = float(prefault_voltage_pu)
    # Line-to-line (Z2 = Z1): faulted-phase current magnitude is sqrt(3)/2 of the
    # 3ph duty at the same Thevenin impedance; X/R and MF are unchanged.
    ll_scale = math.sqrt(3.0) / 2.0 if fault == "2ph" else 1.0

    for pos, bus_id in enumerate(keep):
        vn_kv = net_first.vn_kv[bus_id]
        i_base_ka = _BASE_MVA / (math.sqrt(3.0) * vn_kv)

        # ---- Momentary (first-cycle) 3ph network ---------------------------
        r1_m = float(net_first.r_bus[pos, pos])
        x1_m = float(net_first.x_bus[pos, pos])
        if x1_m <= 0.0:
            continue
        xr_m = (x1_m / r1_m) if r1_m > 1e-12 else float("inf")
        i_m_ex = ll_scale * e_pu * i_base_ka / x1_m
        i_m_ez = ll_scale * e_pu * i_base_ka / math.hypot(r1_m, x1_m)
        if impedance_method == "e_over_x":
            i_m_sym = i_m_ex
        elif impedance_method == "e_over_z":
            i_m_sym = i_m_ez
        else:
            z_th_m = abs(net_first.z_bus_cpx[pos, pos])
            i_m_sym = (ll_scale * e_pu * i_base_ka / z_th_m) if z_th_m > 0.0 else i_m_ez

        asym_exact_mult = (
            math.sqrt(1.0 + 2.0 * math.exp(-2.0 * math.pi / xr_m))
            if math.isfinite(xr_m) and xr_m > 0.0
            else math.sqrt(3.0)
        )
        peak_exact_mult = (
            math.sqrt(2.0) * (1.0 + math.exp(-math.pi / xr_m))
            if math.isfinite(xr_m) and xr_m > 0.0
            else 2.0 * math.sqrt(2.0)
        )

        is_lv = vn_kv <= _LV_MAX_KV
        if is_lv:
            k_bus = (1.0 + math.exp(-math.pi / xr_m)) if math.isfinite(xr_m) and xr_m > 0.0 else 2.0
            k_test = 1.0 + math.exp(-math.pi / _C3713_TEST_XR)
            c3713_mf = max(1.0, k_bus / k_test)
            c3713_duty = c3713_mf * i_m_sym
        else:
            c3713_mf = None
            c3713_duty = None

        # ---- Interrupting network (3ph or 1ph) -----------------------------
        r1_i = float(net_int.r_bus[pos, pos])
        x1_i = float(net_int.x_bus[pos, pos])

        if fault == "1ph":
            if bus_id not in z0_reachable:
                # Ungrounded zero-sequence island -> 0 SLG fault duty.
                result.buses[bus_id] = AnsiBusResult(
                    bus_id=bus_id,
                    vn_kv=vn_kv,
                    is_lv=is_lv,
                    momentary_sym_ka=i_m_sym,
                    momentary_ex_ka=i_m_ex,
                    momentary_ez_ka=i_m_ez,
                    momentary_xr=xr_m,
                    momentary_r_pu=r1_m,
                    momentary_x_pu=x1_m,
                    momentary_asym_1_6_ka=1.6 * i_m_sym,
                    momentary_asym_exact_ka=asym_exact_mult * i_m_sym,
                    momentary_peak_2_7_ka=2.7 * i_m_sym,
                    momentary_peak_2_6_ka=2.6 * i_m_sym,
                    momentary_peak_exact_ka=peak_exact_mult * i_m_sym,
                    lv_c3713_mf=c3713_mf,
                    lv_c3713_duty_ka=c3713_duty,
                    interrupting_sym_ka=0.0,
                    interrupting_ex_ka=0.0,
                    interrupting_ez_ka=0.0,
                    interrupting_xr=0.0,
                    interrupting_r_pu=0.0,
                    interrupting_x_pu=0.0,
                    nacd=1.0,
                    local_generation_fraction=0.0,
                    mf_local=1.0,
                    mf_remote=1.0,
                    multiplying_factor=1.0,
                    interrupting_asym_ka=0.0,
                    ith_ka=0.0,
                    r0_pu=None,
                    x0_pu=None,
                )
                continue
            r0_i, x0_i = z0_map[bus_id]
            r_eq = (2.0 * r1_i + r0_i) / 3.0
            x_eq = (2.0 * x1_i + x0_i) / 3.0
            r0_out: float | None = r0_i
            x0_out: float | None = x0_i
        else:
            r_eq = r1_i
            x_eq = x1_i
            r0_out = None
            x0_out = None

        xr_i = (x_eq / r_eq) if r_eq > 1e-12 else float("inf")
        i_i_ex = ll_scale * e_pu * i_base_ka / x_eq
        i_i_ez = ll_scale * e_pu * i_base_ka / math.hypot(r_eq, x_eq)
        if impedance_method == "e_over_x":
            i_i_sym = i_i_ex
        elif impedance_method == "e_over_z":
            i_i_sym = i_i_ez
        else:
            if fault in ("3ph", "2ph") and net_int.z_bus_cpx is not None:
                z_th_i = abs(net_int.z_bus_cpx[pos, pos])
                i_i_sym = (ll_scale * e_pu * i_base_ka / z_th_i) if z_th_i > 0.0 else i_i_ez
            else:
                # 1ph uses separate sequence networks (2 Z1 + Z0)/3
                i_i_sym = i_i_ez

        if decrement_mode == "local":
            nacd = 0.0
        elif decrement_mode == "remote":
            nacd = 1.0
        else:
            nacd = _compute_nacd(pos, bus_id, net_int, trafo_dists)

        mf_local = ansi_multiplying_factor(
            xr_i, contact_parting_cycles=cpt_cyc, decrement="local_ac_dc", basis=basis, fault=fault
        )
        mf_remote = ansi_multiplying_factor(
            xr_i, contact_parting_cycles=cpt_cyc, decrement="remote_dc_only", basis=basis, fault=fault
        )
        mf = mf_local + nacd * (mf_remote - mf_local)
        i_i_asym = i_i_sym * mf

        ta = (xr_i / (2.0 * math.pi * freq)) if math.isfinite(xr_i) and xr_i > 0.0 else float("inf")
        if not math.isfinite(ta):
            m_factor = 2.0
        elif ta > 0.0 and thermal_time_s > 0.0:
            m_factor = (ta / thermal_time_s) * (1.0 - math.exp(-2.0 * thermal_time_s / ta))
        else:
            m_factor = 0.0
        ith_ka = i_i_sym * math.sqrt(1.0 + max(m_factor, 0.0))

        result.buses[bus_id] = AnsiBusResult(
            bus_id=bus_id,
            vn_kv=vn_kv,
            is_lv=is_lv,
            momentary_sym_ka=i_m_sym,
            momentary_ex_ka=i_m_ex,
            momentary_ez_ka=i_m_ez,
            momentary_xr=xr_m,
            momentary_r_pu=r1_m,
            momentary_x_pu=x1_m,
            momentary_asym_1_6_ka=1.6 * i_m_sym,
            momentary_asym_exact_ka=asym_exact_mult * i_m_sym,
            momentary_peak_2_7_ka=2.7 * i_m_sym,
            momentary_peak_2_6_ka=2.6 * i_m_sym,
            momentary_peak_exact_ka=peak_exact_mult * i_m_sym,
            lv_c3713_mf=c3713_mf,
            lv_c3713_duty_ka=c3713_duty,
            interrupting_sym_ka=i_i_sym,
            interrupting_ex_ka=i_i_ex,
            interrupting_ez_ka=i_i_ez,
            interrupting_xr=xr_i,
            interrupting_r_pu=r_eq,
            interrupting_x_pu=x_eq,
            nacd=nacd,
            local_generation_fraction=1.0 - nacd,
            mf_local=mf_local,
            mf_remote=mf_remote,
            multiplying_factor=mf,
            interrupting_asym_ka=i_i_asym,
            ith_ka=ith_ka,
            r0_pu=r0_out,
            x0_pu=x0_out,
        )
        if net_delayed is not None:
            r_d = float(net_delayed.r_bus[pos, pos])
            x_d = float(net_delayed.x_bus[pos, pos])
            if x_d > 0.0:
                if impedance_method == "e_over_x":
                    i_d = ll_scale * e_pu * i_base_ka / x_d
                elif impedance_method == "e_over_z" or net_delayed.z_bus_cpx is None:
                    i_d = ll_scale * e_pu * i_base_ka / math.hypot(r_d, x_d)
                else:
                    i_d = ll_scale * e_pu * i_base_ka / abs(net_delayed.z_bus_cpx[pos, pos])
                result.buses[bus_id] = replace(
                    result.buses[bus_id],
                    delayed_sym_ka=i_d,
                    delayed_xr=(x_d / r_d) if r_d > 1e-12 else float("inf"),
                )

    if fusion.merged_switch_count > 0:
        in_service_orig = {b.id for b in grid.buses if b.in_service}
        result.buses = expand_bus_results(
            result.buses, fusion.bus_map, only_buses=in_service_orig
        )
        if fusion.collapsed_branch_ids:
            result.messages.append(
                "Left out because both ends are on one bus: "
                + ", ".join(fusion.collapsed_branch_ids) + "."
            )
        if fusion.tied_transformers3w:
            result.messages.append(
                "Two windings on one bus, solved as an equivalent two-winding transformer: "
                + ", ".join(fusion.tied_transformers3w) + "."
            )

    result.converged = bool(result.buses)
    result.messages.append(
        f"IEEE C37.010 ({fault}, {impedance_method}, {basis} basis, "
        f"CPT={cpt_cyc:g} cycles @ {freq:g} Hz, E={e_pu:g} pu, "
        f"motors={'on' if include_motors else 'off'}): "
        "separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed."
    )
    return result


__all__ = [
    "AnsiBusResult",
    "AnsiMotorContribution",
    "AnsiShortCircuitResult",
    "DecrementMode",
    "ImpedanceMethod",
    "RatingBasis",
    "ansi_multiplying_factor",
    "run_c37010_short_circuit",
]
