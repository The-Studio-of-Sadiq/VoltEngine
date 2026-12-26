"""VoltGrid JSON v1.1: the Canonical Grid Model (CGM).

Single source of truth for VoltEngine. One ``grid.volt.json`` holds the
diagram layout, the electrical ratings, catalog references and (optionally)
the last study results, all keyed by stable element ids.

Rules of the contract (v1.1 is strictly additive over v1.0):
- Every element has a unique ``id`` across the whole grid (UUID or slug).
- References (``bus``, ``from_bus``, ``hv_bus`` ...) point to Bus ids (or DcBus ids for DC elements).
- Units are in field names: ``_kv``, ``_v``, ``_mva``, ``_mw``, ``_mvar``, ``_km``, ``_m``,
  ``_ka``, ``_a``, ``_ohm_per_km``, ``_nf_per_km``, ``_percent``, ``_pu``, ``_degree``.
- No country rules live here. Limits come from the active Standards Pack.
"""

from __future__ import annotations

import math
import re
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveFloat, SerializerFunctionWrapHandler, model_serializer, model_validator

SCHEMA_VERSION = "1.2"


def _parse_vector_group_clock(vector_group: str) -> int | None:
    """Return the trailing IEC clock number (0-11) from a vector group, or None."""
    match = re.search(r"[A-Za-z]\s*(\d+)\s*$", vector_group)
    if not match:
        return None
    clock = int(match.group(1))
    return clock if 0 <= clock <= 11 else None


Id = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")]
Positive = Annotated[float, Field(gt=0)]
NonNeg = Annotated[float, Field(ge=0)]


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


# --------------------------------------------------------------------------- layout


class Point(_Base):
    x: float
    y: float


class NodeLayout(_Base):
    """Canvas placement of a symbol (diagram units, y grows downward)."""

    x: float = 0.0
    y: float = 0.0
    rotation: Literal[0, 90, 180, 270] = 0
    width: float | None = None  # buses are drawn as bars; width in diagram units


class EdgeLayout(_Base):
    """Routing of a two-terminal element between its buses."""

    waypoints: list[Point] = Field(default_factory=list)


# --------------------------------------------------------------------------- reliability & elements


class ReliabilityData(_Base):
    """Component reliability data for distribution/system reliability analysis (v1.1)."""

    failure_rate_per_year: NonNeg | None = None
    failure_rate_per_km_year: NonNeg | None = Field(
        default=None, description="Failure rate per km-year (lines and cables only)"
    )
    repair_time_h: NonNeg | None = None
    switching_time_h: NonNeg | None = None


class _Element(_Base):
    id: Id
    name: str = ""
    in_service: bool = True
    catalog_ref: str | None = Field(
        default=None, description="Equipment id in the active Standards Pack catalog"
    )
    tags: dict[str, str] = Field(default_factory=dict)
    reliability: ReliabilityData | None = None


class Bus(_Element):
    kind: Literal["busbar", "node"] = "busbar"
    vn_kv: Positive
    zone: str | None = None
    layout: NodeLayout = Field(default_factory=NodeLayout)


class ExternalGrid(_Element):
    """Utility infeed / slack. Short-circuit data required for IEC 60909."""

    bus: Id
    vm_pu: Positive = 1.0
    va_degree: float = 0.0
    s_sc_max_mva: Positive | None = None
    s_sc_min_mva: Positive | None = None
    rx_max: NonNeg | None = None
    rx_min: NonNeg | None = None
    x0x_max: NonNeg | None = None
    r0x0_max: NonNeg | None = None
    layout: NodeLayout = Field(default_factory=NodeLayout)


class Line(_Element):
    """Overhead line or cable (pi model). Parameters per circuit."""

    kind: Literal["cable", "overhead"] = "cable"
    from_bus: Id
    to_bus: Id
    length_km: Positive
    r_ohm_per_km: NonNeg
    x_ohm_per_km: NonNeg
    c_nf_per_km: NonNeg = 0.0
    max_i_ka: Positive
    parallel: Annotated[int, Field(ge=1)] = 1
    r0_ohm_per_km: NonNeg | None = None
    x0_ohm_per_km: NonNeg | None = None
    c0_nf_per_km: NonNeg | None = None
    endtemp_degree: Positive | None = Field(
        default=None, description="Conductor end temperature for IEC 60909 min-case"
    )
    layout: EdgeLayout = Field(default_factory=EdgeLayout)


class Transformer2W(_Element):
    hv_bus: Id
    lv_bus: Id
    sn_mva: Positive
    vn_hv_kv: Positive
    vn_lv_kv: Positive
    vk_percent: Positive
    vkr_percent: NonNeg
    pfe_kw: NonNeg = 0.0
    i0_percent: NonNeg = 0.0
    vector_group: str = "Dyn11"
    shift_degree: float = Field(
        default=330.0, description="Phase shift HV->LV in degrees (Dyn11 = 330)"
    )
    vk0_percent: NonNeg | None = None
    vkr0_percent: NonNeg | None = None
    tap_side: Literal["hv", "lv"] | None = "hv"
    tap_neutral: int = 0
    tap_min: int = 0
    tap_max: int = 0
    tap_pos: int = 0
    tap_step_percent: NonNeg = 0.0
    parallel: Annotated[int, Field(ge=1)] = 1
    layout: NodeLayout = Field(default_factory=NodeLayout)

    @model_validator(mode="before")
    @classmethod
    def _derive_shift_from_vector_group(cls, data: Any) -> Any:
        if isinstance(data, dict) and "shift_degree" not in data and "vector_group" in data:
            vg = data.get("vector_group")
            if isinstance(vg, str):
                clock = _parse_vector_group_clock(vg)
                if clock is not None:
                    return {**data, "shift_degree": float(clock * 30)}
        return data


class Transformer3W(_Element):
    """Three-winding transformer mirroring the pandapower ``trafo3w`` convention (v1.1)."""

    hv_bus: Id
    mv_bus: Id
    lv_bus: Id
    sn_hv_mva: Positive
    sn_mv_mva: Positive
    sn_lv_mva: Positive
    vn_hv_kv: Positive
    vn_mv_kv: Positive
    vn_lv_kv: Positive
    vk_hv_percent: Positive = Field(description="Short-circuit voltage HV-MV (%)")
    vk_mv_percent: Positive = Field(description="Short-circuit voltage MV-LV (%)")
    vk_lv_percent: Positive = Field(description="Short-circuit voltage HV-LV (%)")
    vkr_hv_percent: NonNeg
    vkr_mv_percent: NonNeg
    vkr_lv_percent: NonNeg
    vk0_hv_percent: NonNeg | None = None
    vk0_mv_percent: NonNeg | None = None
    vk0_lv_percent: NonNeg | None = None
    vkr0_hv_percent: NonNeg | None = None
    vkr0_mv_percent: NonNeg | None = None
    vkr0_lv_percent: NonNeg | None = None
    pfe_kw: NonNeg = 0.0
    i0_percent: NonNeg = 0.0
    vector_group: str = "YNyn0d5"
    shift_mv_degree: float = 0.0
    shift_lv_degree: float = 150.0
    tap_side: Literal["hv", "mv", "lv"] | None = "hv"
    tap_neutral: int = 0
    tap_min: int = 0
    tap_max: int = 0
    tap_pos: int = 0
    tap_step_percent: NonNeg = 0.0
    layout: NodeLayout = Field(default_factory=NodeLayout)


class Load(_Element):
    bus: Id
    p_mw: float
    q_mvar: float = 0.0
    scaling: NonNeg = 1.0
    kind: Literal["general", "motor", "lighting", "hvac", "industrial"] = "general"
    phases: Literal["abc", "a", "b", "c", "ab", "bc", "ca"] = "abc"
    connection: Literal["wye", "delta"] = "wye"
    p_a_mw: float | None = None
    p_b_mw: float | None = None
    p_c_mw: float | None = None
    q_a_mvar: float | None = None
    q_b_mvar: float | None = None
    q_c_mvar: float | None = None
    customers: Annotated[int, Field(ge=0)] | None = None
    layout: NodeLayout = Field(default_factory=NodeLayout)

    @model_validator(mode="after")
    def _check_phase_sums(self) -> "Load":
        per_phase = (
            self.p_a_mw,
            self.p_b_mw,
            self.p_c_mw,
            self.q_a_mvar,
            self.q_b_mvar,
            self.q_c_mvar,
        )
        if any(v is not None for v in per_phase):
            p_sum = (self.p_a_mw or 0.0) + (self.p_b_mw or 0.0) + (self.p_c_mw or 0.0)
            q_sum = (self.q_a_mvar or 0.0) + (self.q_b_mvar or 0.0) + (self.q_c_mvar or 0.0)
            if abs(p_sum - self.p_mw) > 1e-6 * max(1.0, abs(self.p_mw)):
                raise ValueError(
                    f"load {self.id!r}: p_mw ({self.p_mw}) must equal sum of "
                    f"p_a_mw + p_b_mw + p_c_mw ({p_sum})"
                )
            if abs(q_sum - self.q_mvar) > 1e-6 * max(1.0, abs(self.q_mvar)):
                raise ValueError(
                    f"load {self.id!r}: q_mvar ({self.q_mvar}) must equal sum of "
                    f"q_a_mvar + q_b_mvar + q_c_mvar ({q_sum})"
                )
        return self


class StaticGenerator(_Element):
    """Inverter-based / PQ generation: solar PV, wind, fuel cell."""

    bus: Id
    kind: Literal["pv", "wind", "other"] = "pv"
    p_mw: NonNeg
    q_mvar: float = 0.0
    sn_mva: Positive | None = None
    k_sc: Positive = Field(
        default=1.2, description="IEC 60909 ratio of short-circuit to rated current"
    )
    scaling: NonNeg = 1.0
    layout: NodeLayout = Field(default_factory=NodeLayout)


class Generator(_Element):
    """Synchronous machine (PV bus, or slack if ``slack`` is true)."""

    bus: Id
    p_mw: NonNeg
    vm_pu: Positive = 1.0
    sn_mva: Positive
    max_p_mw: NonNeg | None = Field(
        default=None,
        description="Highest active power the unit can give (MW). Empty: the MVA rating is used",
    )
    vn_kv: Positive | None = None
    xdss_pu: Positive | None = Field(default=None, description="Subtransient reactance x''d")
    rdss_ohm: NonNeg | None = None
    cos_phi: Annotated[float, Field(gt=0, le=1)] | None = None
    min_q_mvar: float | None = None
    max_q_mvar: float | None = None
    slack: bool = False
    xd_pu: Positive | None = Field(default=None, description="Synchronous reactance xd (pu, machine base)")
    xdp_pu: Positive | None = Field(default=None, description="Transient reactance x'd (pu, machine base)")
    x2_pu: Positive | None = Field(default=None, description="Negative-sequence reactance x2 (pu, machine base)")
    r2_pu: NonNeg | None = Field(default=None, description="Negative-sequence resistance r2 (pu, machine base)")
    x0_pu: Positive | None = Field(default=None, description="Zero-sequence reactance x0 (pu, machine base)")
    r0_pu: NonNeg | None = Field(default=None, description="Zero-sequence resistance r0 (pu, machine base)")
    neutral_earthing: Literal["isolated", "solid", "impedance"] = "isolated"
    earthing_r_ohm: NonNeg | None = None
    earthing_x_ohm: NonNeg | None = None
    h_s: NonNeg | None = Field(default=None, description="Inertia constant H (s, machine base)")
    d_pu: NonNeg | None = Field(default=None, description="Damping coefficient D (pu power per pu speed, machine base)")
    t_dp0_s: Positive | None = Field(default=None, description="d-axis transient open-circuit time constant T'd0 (s)")
    t_dpp0_s: Positive | None = Field(default=None, description="d-axis subtransient open-circuit time constant T''d0 (s)")
    layout: NodeLayout = Field(default_factory=NodeLayout)

    def mw_limit(self) -> float:
        """Highest active power the unit can give (MW)."""
        return float(self.max_p_mw if self.max_p_mw is not None else self.sn_mva)

    @model_serializer(mode="wrap")
    def _omit_empty_mw_limit(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        data = handler(self)
        if self.max_p_mw is None:
            data.pop("max_p_mw", None)
        return data


class Motor(_Element):
    """Rotating induction or synchronous motor with short-circuit contribution (v1.1)."""

    bus: Id
    kind: Literal["induction", "synchronous"] = "induction"
    pn_mech_mw: Positive
    vn_kv: Positive | None = None
    cos_phi: Annotated[float, Field(gt=0, le=1)] = 0.85
    efficiency_percent: Annotated[float, Field(gt=0, le=100)] = 95.0
    loading_percent: NonNeg = 100.0
    lrc_pu: Positive = Field(default=6.0, description="Locked-rotor / rated current I_LR / I_rM")
    rx: NonNeg | None = Field(default=None, description="Locked-rotor R/X ratio (None = IEC 60909 default)")
    poles: Annotated[int, Field(ge=2)] | None = Field(default=None, description="Number of poles (None assumes 4 poles / 2 pole pairs)")
    xdss_pu: Positive | None = None
    xdp_pu: Positive | None = None
    xd_pu: Positive | None = None
    hp_override: Positive | None = Field(default=None, description="ANSI C37.010 horsepower bracket override")
    layout: NodeLayout = Field(default_factory=NodeLayout)

    def electrical_power(self) -> tuple[float, float]:
        """Electrical active and reactive power drawn by the motor (MW, Mvar)."""
        p_mw = (
            float(self.pn_mech_mw)
            * (float(self.loading_percent) / 100.0)
            / (float(self.efficiency_percent) / 100.0)
        )
        q_mvar = p_mw * math.tan(math.acos(float(self.cos_phi))) if self.cos_phi < 1.0 else 0.0
        return p_mw, q_mvar


class Storage(_Element):
    """Battery energy storage (BESS). p_mw > 0 = charging (load convention)."""

    bus: Id
    p_mw: float = 0.0
    max_e_mwh: Positive
    soc_percent: Annotated[float, Field(ge=0, le=100)] = 50.0
    sn_mva: Positive | None = None
    layout: NodeLayout = Field(default_factory=NodeLayout)


class Shunt(_Element):
    """Capacitor / reactor bank. q_mvar > 0 = reactor (absorbs), < 0 = capacitor."""

    bus: Id
    q_mvar: float
    p_mw: NonNeg = 0.0
    vn_kv: Positive | None = None
    layout: NodeLayout = Field(default_factory=NodeLayout)


class Switch(_Element):
    """Breaker / disconnector at ``bus``, on the terminal of ``element``.

    ``element_type == "bus"`` makes it a bus-coupler between ``bus`` and the bus
    ``element``. Ratings feed the breaker-duty check (Icu >= Ik'', Icm >= ip).
    """

    kind: Literal["CB", "LBS", "DS", "FUSE"] = "CB"
    instrument: Literal["CT", "PT"] | None = None
    bus: Id
    element_type: Literal["line", "transformer", "transformer3w", "bus"]
    element: Id
    closed: bool = True
    rated_breaking_ka: Positive | None = Field(default=None, description="Icu / Isc")
    rated_making_ka: Positive | None = Field(default=None, description="Icm (peak)")
    rated_current_a: Positive | None = None
    layout: NodeLayout = Field(default_factory=NodeLayout)


# --------------------------------------------------------------------------- dc & earthing (v1.1)


class DcBus(_Element):
    """DC distribution bus (v1.1)."""

    vn_v: Positive
    layout: NodeLayout = Field(default_factory=NodeLayout)


class Battery(_Element):
    """Stationary battery bank for IEEE 485/1115 sizing and DC studies (v1.1)."""

    dc_bus: Id
    chemistry: Literal["lead_acid_vla", "lead_acid_vrla", "nicd", "li_ion"]
    cells: Annotated[int, Field(ge=1)]
    capacity_ah: Positive
    capacity_rate_h: Positive = 8.0
    v_cell_float: Positive
    v_cell_end: Positive
    internal_r_mohm: NonNeg | None = Field(
        default=None, description="Internal resistance per cell (milliohm) for DC fault current"
    )
    kt_curve: list[tuple[PositiveFloat, PositiveFloat]] | None = Field(
        default=None,
        description=(
            "IEEE 485 capacity rating factor curve to v_cell_end: [[minutes, Kt], ...] with "
            "Kt = rated Ah / amperes for that duration (from the manufacturer's discharge table)"
        ),
    )
    kt_table: str | None = Field(
        default=None,
        description=(
            "Name of a built-in published Kt table (solvers/kt_tables.py, listed at "
            "GET /studies/dc-system/kt-tables) used when kt_curve is absent. When null, a "
            "recommended published table is selected by chemistry and v_cell_end; the Peukert "
            "approximation is used only when neither applies."
        ),
    )
    temperature_c: float = 25.0
    aging_factor: Positive = 1.25
    design_margin: Positive = 1.10
    layout: NodeLayout = Field(default_factory=NodeLayout)


class Charger(_Element):
    """Battery charger bridging an AC bus to a DC bus (v1.1)."""

    ac_bus: Id
    dc_bus: Id
    rated_a: Positive
    efficiency_percent: Annotated[float, Field(gt=0, le=100)]
    current_limit_percent: Positive = 110.0
    layout: NodeLayout = Field(default_factory=NodeLayout)


class DutyStep(_Base):
    """Single step in a DC load duty cycle (v1.1)."""

    start_min: NonNeg
    duration_min: Positive
    current_a: NonNeg | None = None
    power_w: NonNeg | None = None

    @model_validator(mode="after")
    def _check_magnitude(self) -> "DutyStep":
        if self.current_a is None and self.power_w is None:
            raise ValueError("DutyStep requires current_a or power_w")
        return self


class DcLoad(_Element):
    """DC load with optional duty cycle profile (v1.1)."""

    dc_bus: Id
    kind: Literal["continuous", "momentary", "noncontinuous"] = "continuous"
    duty_cycle: list[DutyStep] = Field(default_factory=list)
    layout: NodeLayout = Field(default_factory=NodeLayout)


class DcLine(_Element):
    """DC feeder cable between two DC buses (v1.1)."""

    from_dc_bus: Id
    to_dc_bus: Id
    length_m: Positive
    r_ohm_per_km: NonNeg
    max_i_a: Positive
    layout: EdgeLayout = Field(default_factory=EdgeLayout)


class EarthingGrid(_Element):
    """IEEE 80 substation earthing grid specification (v1.1)."""

    bus: Id
    length_m: Positive
    width_m: Positive
    spacing_m: Positive
    burial_depth_m: Positive = 0.5
    conductor_mm2: Positive
    conductor_diameter_m: Positive | None = Field(
        default=None,
        description="Grid conductor diameter d (m) for Km; default from conductor_mm2 as a solid round conductor",
    )
    conductor_material: str = Field(
        default="copper_annealed",
        description=(
            "IEEE 80 Table 1 conductor material: copper_annealed, copper_hard, copper_clad_steel_40, "
            "copper_clad_steel_30, aluminum, steel_1020, stainless_clad_steel, zinc_coated_steel"
        ),
    )
    ambient_temp_c: float = Field(default=40.0, description="Ambient temperature Ta for conductor sizing (C)")
    rods: Annotated[int, Field(ge=0)] = 0
    rod_length_m: NonNeg = 0.0
    rods_on_perimeter: bool = Field(
        default=True,
        description="Rods along the perimeter/corners (IEEE 80 Kii=1 and the 1.55+1.22 LM form)",
    )
    x_r_ratio: NonNeg | None = Field(
        default=None,
        description="System X/R at the fault for the IEEE 80 decrement factor Df; omitted means Df = 1",
    )
    soil_resistivity_ohm_m: Positive
    soil_resistivity2_ohm_m: Positive | None = Field(
        default=None,
        description="Second (lower) layer resistivity rho2 (ohm·m) for the two-layer soil model; set together with soil_layer_depth_m",
    )
    soil_layer_depth_m: Positive | None = Field(
        default=None,
        description="Thickness d (m) of the upper soil layer for the two-layer model; set together with soil_resistivity2_ohm_m",
    )
    surface_layer_ohm_m: Positive | None = None
    surface_layer_m: NonNeg | None = None
    fault_duration_s: Positive = 0.5
    body_weight_kg: Literal[50, 70] = 70
    split_factor: Annotated[float, Field(gt=0, le=1)] = 1.0
    layout: NodeLayout = Field(default_factory=NodeLayout)

    @model_validator(mode="after")
    def _two_layer_pair(self):
        if (self.soil_resistivity2_ohm_m is None) != (self.soil_layer_depth_m is None):
            raise ValueError(
                "Two-layer soil needs both soil_resistivity2_ohm_m (rho2) and soil_layer_depth_m (upper-layer thickness d)."
            )
        return self


# --------------------------------------------------------------------------- results


class BusResult(_Base):
    vm_pu: float
    va_degree: float
    p_mw: float = 0.0
    q_mvar: float = 0.0


class BranchResult(_Base):
    loading_percent: float
    i_ka: float
    p_from_mw: float
    q_from_mvar: float
    p_to_mw: float
    q_to_mvar: float
    pl_mw: float = 0.0
    ql_mvar: float = 0.0


class Transformer3WBranchResult(_Base):
    loading_percent: float
    i_hv_ka: float
    i_mv_ka: float
    i_lv_ka: float
    p_hv_mw: float
    p_mv_mw: float
    p_lv_mw: float
    q_hv_mvar: float
    q_mv_mvar: float
    q_lv_mvar: float
    pl_mw: float = 0.0
    ql_mvar: float = 0.0


class ShortCircuitBusResult(_Base):
    ikss_ka: float
    ip_ka: float | None = None
    ith_ka: float | None = None
    skss_mw: float | None = None
    interrupting_ka: float | None = Field(
        default=None, description="ANSI C37.010 asymmetrical interrupting duty at contact parting (ANSI path only, A6)"
    )
    local_generation_fraction: float | None = Field(
        default=None,
        description="Share of fault current from local synchronous machines (ANSI decrement split, A6)",
    )
    momentary_sym_ka: float | None = Field(
        default=None,
        description="ANSI C37.010 first-cycle (momentary) symmetrical duty, kA rms (ANSI path only)",
    )
    delayed_sym_ka: float | None = Field(
        default=None,
        description="ANSI C37.010 30-cycle (time-delayed) symmetrical duty, kA rms (ANSI 3ph/2ph path only)",
    )


class Violation(_Base):
    rule: str = Field(description="Dotted rules.yaml path, e.g. load_flow.bus_voltage_pu")
    element: Id
    severity: Literal["info", "warning", "critical"]
    value: float
    limit: float
    message: str


class BusResult3Ph(_Base):
    """Per-phase bus result for unbalanced load flow (v1.1)."""

    vm_a_pu: float
    va_a_degree: float
    vm_b_pu: float
    va_b_degree: float
    vm_c_pu: float
    va_c_degree: float
    vuf_percent: float | None = None
    lvur_percent: float | None = None
    p_a_mw: float = 0.0
    p_b_mw: float = 0.0
    p_c_mw: float = 0.0
    q_a_mvar: float = 0.0
    q_b_mvar: float = 0.0
    q_c_mvar: float = 0.0
    in_ka: float | None = None


class DcBusResult(_Base):
    vn_v: float
    v_min_v: float | None = None
    v_float_v: float | None = None
    ik_ka: float | None = None


class DcResults(_Base):
    buses: dict[str, DcBusResult] = Field(default_factory=dict)
    battery_required_ah: dict[str, float] = Field(default_factory=dict)
    charger_required_a: dict[str, float] = Field(default_factory=dict)
    messages: list[str] = Field(default_factory=list)


class LoadPointReliabilityResult(_Base):
    lambda_per_year: float
    r_h: float
    u_h_per_year: float
    ens_mwh_per_year: float = 0.0


class ReliabilityResults(_Base):
    saifi: float | None = None
    saidi: float | None = None
    caidi: float | None = None
    asai: float | None = None
    ens_mwh: float | None = None
    aens_mwh: float | None = None
    load_points: dict[str, LoadPointReliabilityResult] = Field(default_factory=dict)
    defaulted_elements: list[str] = Field(default_factory=list)


class EarthingGridResult(_Base):
    rg_ohm: float
    gpr_v: float
    em_v: float
    es_v: float
    e_touch_tolerable_v: float
    e_step_tolerable_v: float
    min_conductor_mm2: float
    passed: bool
    soil_model: str | None = None  # "uniform" | "two-layer"
    rho_eq_ohm_m: float | None = None  # equivalent resistivity used for Rg (two-layer)
    reflection_k: float | None = None  # (rho2-rho1)/(rho2+rho1) (two-layer)


class EarthingResults(_Base):
    grids: dict[str, EarthingGridResult] = Field(default_factory=dict)


class StudyResults(_Base):
    study: Literal["load_flow", "short_circuit"]
    converged: bool
    solver: str
    solver_version: str
    pack_id: str | None = None
    pack_version: str | None = None
    elapsed_ms: float | None = None
    fault: str | None = None  # short circuit: "3ph" | "1ph" | "2ph"
    case: Literal["max", "min"] | None = None
    buses: dict[str, BusResult] = Field(default_factory=dict)
    lines: dict[str, BranchResult] = Field(default_factory=dict)
    transformers: dict[str, BranchResult] = Field(default_factory=dict)
    transformers3w: dict[str, Transformer3WBranchResult] = Field(default_factory=dict)
    short_circuit: dict[str, ShortCircuitBusResult] = Field(default_factory=dict)
    violations: list[Violation] = Field(default_factory=list)
    messages: list[str] = Field(default_factory=list)
    bus_results_3ph: dict[str, BusResult3Ph] | None = None
    dc_results: DcResults | None = None
    reliability_results: ReliabilityResults | None = None
    earthing_results: EarthingResults | None = None


# --------------------------------------------------------------------------- grid


class PackRef(_Base):
    id: str = "pack-iec-global"
    version: str = "1.0.0"


class Annotation(_Base):
    """Free-text note pinned to the diagram canvas (not an electrical element)."""

    id: Id
    text: str = ""
    x: float = 0.0
    y: float = 0.0


class DiagramItem(_Base):
    """Placement of a node element on an extra diagram (schema 1.2)."""

    id: Id
    x: float
    y: float
    width: float | None = None
    rotation: Literal[0, 90, 180, 270] = 0


class Diagram(_Base):
    """Named extra drawing showing a subset of the network (schema 1.2)."""

    id: Id
    name: Annotated[str, Field(min_length=1, max_length=128)]
    items: list[DiagramItem] = Field(default_factory=list)
    annotations: list[Annotation] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_unique_ids(self) -> "Diagram":
        seen_items: set[str] = set()
        for item in self.items:
            if item.id in seen_items:
                raise ValueError(f"diagram {self.id!r}: duplicate item id {item.id!r}")
            seen_items.add(item.id)
        seen_anns: set[str] = set()
        for ann in self.annotations:
            if ann.id in seen_anns:
                raise ValueError(f"diagram {self.id!r}: duplicate annotation id {ann.id!r}")
            seen_anns.add(ann.id)
        return self


class SubstationLayout(_Base):
    """Canvas placement of a substation block on the overview (schema 1.2)."""

    x: float
    y: float


class Substation(_Base):
    """Substation container grouping busbars and an optional detail diagram (schema 1.2)."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    id: Id
    name: Annotated[str, Field(min_length=1, max_length=128)]
    buses: list[Id] = Field(default_factory=list)
    diagram_id: str | None = None
    layout: SubstationLayout | None = None

    @model_validator(mode="after")
    def _check_unique_buses(self) -> "Substation":
        seen_buses: set[str] = set()
        for bus_id in self.buses:
            if bus_id in seen_buses:
                raise ValueError(f"substation {self.id!r}: duplicate bus id {bus_id!r}")
            seen_buses.add(bus_id)
        return self


class Relay(_Base):
    """Overcurrent protection relay protecting a bus (TCC coordination, A1/A2).

    ``pickup_a`` is the primary-referred pickup current in amperes (i.e. the
    setting seen on the primary side, at the voltage of ``bus``). ``tms`` is
    the time multiplier setting for inverse-time curves, or the definite time
    delay in seconds for ``definitive_time`` curves.
    """

    id: Id
    name: str = ""
    bus: Id
    element: Id | None = Field(
        default=None,
        description=(
            "Circuit the relay measures: a line, transformer or supply at `bus`. "
            "Relays are treated as phase overcurrent relays; an earth-fault relay "
            "does not see a three-phase arc."
        ),
    )
    ct_primary_a: float = Field(default=100.0, gt=0)
    ct_secondary_a: float = Field(default=5.0, gt=0)
    curve: str = "iec_standard_inverse"
    pickup_a: float = Field(default=100.0, gt=0, description="Primary-referred pickup current (A)")
    tms: float = Field(default=0.5, gt=0)


class CoordinationPair(_Base):
    """Upstream/downstream relay pair checked for a minimum CTI margin."""

    id: Id
    upstream_relay: Id
    downstream_relay: Id
    required_cti_s: float = Field(default=0.30, gt=0)


class VoltGrid(_Base):
    schema_version: Literal["1.0", "1.1", "1.2"] = SCHEMA_VERSION
    id: Id
    name: str = ""
    description: str = ""
    frequency_hz: Literal[50, 60] = 50
    sn_mva: Positive = Field(default=1.0, description="System base power for p.u.")
    standards_pack: PackRef = Field(default_factory=PackRef)

    buses: list[Bus] = Field(default_factory=list)
    external_grids: list[ExternalGrid] = Field(default_factory=list)
    lines: list[Line] = Field(default_factory=list)
    transformers: list[Transformer2W] = Field(default_factory=list)
    transformers3w: list[Transformer3W] = Field(default_factory=list)
    loads: list[Load] = Field(default_factory=list)
    static_generators: list[StaticGenerator] = Field(default_factory=list)
    generators: list[Generator] = Field(default_factory=list)
    motors: list[Motor] = Field(default_factory=list)
    storages: list[Storage] = Field(default_factory=list)
    shunts: list[Shunt] = Field(default_factory=list)
    switches: list[Switch] = Field(default_factory=list)
    dc_buses: list[DcBus] = Field(default_factory=list)
    batteries: list[Battery] = Field(default_factory=list)
    chargers: list[Charger] = Field(default_factory=list)
    dc_loads: list[DcLoad] = Field(default_factory=list)
    dc_lines: list[DcLine] = Field(default_factory=list)
    earthing_grids: list[EarthingGrid] = Field(default_factory=list)
    annotations: list[Annotation] = Field(
        default_factory=list, description="Free-text diagram annotations pinned to canvas coordinates"
    )
    relays: list[Relay] = Field(
        default_factory=list, description="Overcurrent relays for TCC coordination (protection model, A2)"
    )
    coordination_pairs: list[CoordinationPair] = Field(
        default_factory=list, description="Upstream/downstream relay pairs checked for CTI margin"
    )

    substations: list[Substation] = Field(default_factory=list, description="Substation containers (schema 1.2)")
    voltage_levels: list[dict] = Field(default_factory=list, description="Voltage level groups (schema 1.2)")
    bays: list[dict] = Field(default_factory=list, description="Bay containers (schema 1.2)")
    diagrams: list[Diagram] = Field(default_factory=list, description="Diagram definitions (schema 1.2)")

    results: dict[str, StudyResults] = Field(
        default_factory=dict, description="Last results per study name"
    )

    # ------------------------------------------------------------------ helpers
    ELEMENT_LISTS: ClassVar[tuple[str, ...]] = (
        "buses",
        "external_grids",
        "lines",
        "transformers",
        "transformers3w",
        "loads",
        "static_generators",
        "generators",
        "motors",
        "storages",
        "shunts",
        "switches",
        "dc_buses",
        "batteries",
        "chargers",
        "dc_loads",
        "dc_lines",
        "earthing_grids",
    )

    def all_elements(self):
        for name in self.ELEMENT_LISTS:
            yield from getattr(self, name)

    def bus_ids(self) -> set[str]:
        return {b.id for b in self.buses}

    def dc_bus_ids(self) -> set[str]:
        return {b.id for b in self.dc_buses}

    def _check_v10_compatibility(self) -> None:
        v11_lists = (
            "transformers3w",
            "motors",
            "dc_buses",
            "batteries",
            "chargers",
            "dc_loads",
            "dc_lines",
            "earthing_grids",
        )
        for list_name in v11_lists:
            if getattr(self, list_name):
                raise ValueError(
                    f"schema_version '1.0' does not support {list_name}; "
                    "set schema_version to '1.1'"
                )
        for el in self.all_elements():
            if el.reliability is not None:
                raise ValueError(
                    f"schema_version '1.0' does not support {el.id}.reliability; "
                    "set schema_version to '1.1'"
                )
        for g in self.generators:
            for field_name in (
                "xd_pu",
                "xdp_pu",
                "x2_pu",
                "r2_pu",
                "x0_pu",
                "r0_pu",
                "earthing_r_ohm",
                "earthing_x_ohm",
                "h_s",
                "d_pu",
                "t_dp0_s",
                "t_dpp0_s",
            ):
                if getattr(g, field_name) is not None:
                    raise ValueError(
                        f"schema_version '1.0' does not support generators[{g.id}].{field_name}; "
                        "set schema_version to '1.1'"
                    )
            if g.neutral_earthing != "isolated":
                raise ValueError(
                    f"schema_version '1.0' does not support generators[{g.id}].neutral_earthing; "
                    "set schema_version to '1.1'"
                )
        for ld in self.loads:
            if ld.phases != "abc":
                raise ValueError(
                    f"schema_version '1.0' does not support loads[{ld.id}].phases; "
                    "set schema_version to '1.1'"
                )
            if ld.connection != "wye":
                raise ValueError(
                    f"schema_version '1.0' does not support loads[{ld.id}].connection; "
                    "set schema_version to '1.1'"
                )
            for field_name in (
                "p_a_mw",
                "p_b_mw",
                "p_c_mw",
                "q_a_mvar",
                "q_b_mvar",
                "q_c_mvar",
                "customers",
            ):
                if getattr(ld, field_name) is not None:
                    raise ValueError(
                        f"schema_version '1.0' does not support loads[{ld.id}].{field_name}; "
                        "set schema_version to '1.1'"
                    )
        for sw in self.switches:
            if sw.element_type == "transformer3w":
                raise ValueError(
                    f"schema_version '1.0' does not support switches[{sw.id}].element_type='transformer3w'; "
                    "set schema_version to '1.1'"
                )
        for key, res in self.results.items():
            for field_name in (
                "bus_results_3ph",
                "dc_results",
                "reliability_results",
                "earthing_results",
            ):
                if getattr(res, field_name) is not None:
                    raise ValueError(
                        f"schema_version '1.0' does not support results[{key}].{field_name}; "
                        "set schema_version to '1.1'"
                    )

    @model_validator(mode="after")
    def _check_integrity(self) -> "VoltGrid":
        if self.schema_version == "1.0":
            self._check_v10_compatibility()

        seen: set[str] = set()
        for el in self.all_elements():
            if el.id in seen:
                raise ValueError(f"duplicate element id: {el.id!r}")
            seen.add(el.id)
            if (
                el.reliability is not None
                and el.reliability.failure_rate_per_km_year is not None
                and not isinstance(el, Line)
            ):
                raise ValueError(
                    f"{el.id}.reliability.failure_rate_per_km_year is only allowed on lines and cables"
                )
        element_ids = set(seen)
        for ann in self.annotations:
            if ann.id in seen:
                raise ValueError(f"duplicate annotation id: {ann.id!r}")
            seen.add(ann.id)
        seen_diagrams: set[str] = set()
        for diagram in self.diagrams:
            if diagram.id in seen_diagrams:
                raise ValueError(f"duplicate diagram id: {diagram.id!r}")
            seen_diagrams.add(diagram.id)
            for ann in diagram.annotations:
                if ann.id in element_ids:
                    raise ValueError(
                        f"diagram {diagram.id!r}: annotation id {ann.id!r} collides with an element id"
                    )
        seen_substations: set[str] = set()
        bus_to_substation: dict[str, str] = {}
        for substation in self.substations:
            if substation.id in seen_substations:
                raise ValueError(f"duplicate substation id: {substation.id!r}")
            if substation.id in element_ids:
                raise ValueError(
                    f"substation id {substation.id!r} collides with an element id"
                )
            if substation.id in seen_diagrams:
                raise ValueError(
                    f"substation id {substation.id!r} collides with a diagram id"
                )
            seen_substations.add(substation.id)
            for bus_id in substation.buses:
                if bus_id in bus_to_substation:
                    other_id = bus_to_substation[bus_id]
                    raise ValueError(
                        f"bus {bus_id!r} cannot belong to both substation {other_id!r} and substation {substation.id!r}"
                    )
                bus_to_substation[bus_id] = substation.id
        bus_ids = {bus.id for bus in self.buses}
        relay_ids: set[str] = set()
        for relay in self.relays:
            if relay.id in seen:
                raise ValueError(f"duplicate relay id: {relay.id!r}")
            seen.add(relay.id)
            relay_ids.add(relay.id)
            if relay.bus not in bus_ids:
                raise ValueError(f"relay {relay.id!r} references unknown bus {relay.bus!r}")
            if relay.element is not None and relay.element not in element_ids:
                raise ValueError(f"relay {relay.id!r} references unknown element {relay.element!r}")
        for pair in self.coordination_pairs:
            if pair.id in seen:
                raise ValueError(f"duplicate coordination pair id: {pair.id!r}")
            seen.add(pair.id)
            for ref in (pair.upstream_relay, pair.downstream_relay):
                if ref not in relay_ids:
                    raise ValueError(f"coordination pair {pair.id!r} references unknown relay {ref!r}")

        buses = self.bus_ids()
        dc_buses = self.dc_bus_ids()

        def need(ref: str, owner: str, field: str) -> None:
            if ref not in buses:
                raise ValueError(f"{owner}.{field} references unknown bus {ref!r}")

        def need_dc(ref: str, owner: str, field: str) -> None:
            if ref not in dc_buses:
                raise ValueError(f"{owner}.{field} references unknown DC bus {ref!r}")

        for e in self.external_grids:
            need(e.bus, e.id, "bus")
        for ln in self.lines:
            need(ln.from_bus, ln.id, "from_bus")
            need(ln.to_bus, ln.id, "to_bus")
            if ln.from_bus == ln.to_bus:
                raise ValueError(f"line {ln.id!r} connects a bus to itself")
        for t in self.transformers:
            need(t.hv_bus, t.id, "hv_bus")
            need(t.lv_bus, t.id, "lv_bus")
            if t.hv_bus == t.lv_bus:
                raise ValueError(f"transformer {t.id!r} connects a bus to itself")
        for t3 in self.transformers3w:
            need(t3.hv_bus, t3.id, "hv_bus")
            need(t3.mv_bus, t3.id, "mv_bus")
            need(t3.lv_bus, t3.id, "lv_bus")
            if len({t3.hv_bus, t3.mv_bus, t3.lv_bus}) != 3:
                raise ValueError(
                    f"transformer3w {t3.id!r} must connect three distinct buses"
                )
        for coll in (
            self.loads,
            self.static_generators,
            self.generators,
            self.motors,
            self.storages,
            self.shunts,
            self.earthing_grids,
        ):
            for el in coll:
                need(el.bus, el.id, "bus")

        for b in self.batteries:
            need_dc(b.dc_bus, b.id, "dc_bus")
        for dl in self.dc_loads:
            need_dc(dl.dc_bus, dl.id, "dc_bus")
        for dln in self.dc_lines:
            need_dc(dln.from_dc_bus, dln.id, "from_dc_bus")
            need_dc(dln.to_dc_bus, dln.id, "to_dc_bus")
            if dln.from_dc_bus == dln.to_dc_bus:
                raise ValueError(f"dc_line {dln.id!r} connects a DC bus to itself")
        for ch in self.chargers:
            need(ch.ac_bus, ch.id, "ac_bus")
            need_dc(ch.dc_bus, ch.id, "dc_bus")

        lines = {ln.id: ln for ln in self.lines}
        trafos = {t.id: t for t in self.transformers}
        trafos3w = {t3.id: t3 for t3 in self.transformers3w}
        for s in self.switches:
            need(s.bus, s.id, "bus")
            if s.element_type == "bus":
                need(s.element, s.id, "element")
            elif s.element_type == "line":
                ln = lines.get(s.element)
                if ln is None:
                    raise ValueError(f"switch {s.id!r} references unknown line {s.element!r}")
                if s.bus not in (ln.from_bus, ln.to_bus):
                    raise ValueError(f"switch {s.id!r}: bus is not a terminal of line {ln.id!r}")
            elif s.element_type == "transformer":
                t = trafos.get(s.element)
                if t is None:
                    raise ValueError(
                        f"switch {s.id!r} references unknown transformer {s.element!r}"
                    )
                if s.bus not in (t.hv_bus, t.lv_bus):
                    raise ValueError(
                        f"switch {s.id!r}: bus is not a terminal of transformer {t.id!r}"
                    )
            else:
                t3 = trafos3w.get(s.element)
                if t3 is None:
                    raise ValueError(
                        f"switch {s.id!r} references unknown transformer3w {s.element!r}"
                    )
                if s.bus not in (t3.hv_bus, t3.mv_bus, t3.lv_bus):
                    raise ValueError(
                        f"switch {s.id!r}: bus is not a terminal of transformer3w {t3.id!r}"
                    )
        return self


def json_schema() -> dict:
    """JSON Schema for VoltGrid v1.2 (used to generate the TypeScript types)."""
    schema = VoltGrid.model_json_schema()
    schema["$id"] = "https://voltengine.dev/schemas/voltgrid.v1.schema.json"
    schema["title"] = "VoltGrid v1.2"
    return schema
