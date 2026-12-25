# VoltGrid v1.1: design

Owner decision 2026-12-14: unfreeze the schema for one additive release. v1.1 adds what the next studies need: three-winding transformers, motors as short-circuit sources, generator sequence, earthing and dynamic data, unbalanced loads, reliability data, DC systems and earthing grids.

## Rules

- **Additive only.** Every v1.0 file must load unchanged and give the same results. All new fields are optional or have defaults that reproduce v1.0 behaviour. New element lists default to empty.
- `schema_version: Literal["1.0", "1.1"]`, default `"1.1"`. A v1.0 file keeps its `"1.0"` value when loaded; a file that uses any v1.1 field must say `"1.1"`. The validator refuses v1.1 content in a file marked `"1.0"`, with a message naming the field.
- Units are in the field names, as in v1.0. Ids are unique across all lists, including the new ones.
- `json_schema()` title becomes "VoltGrid v1.1"; the schema file stays `standards/schemas/voltgrid.v1.schema.json` (same major version), and the TypeScript types are regenerated from it.

## 1. Three-winding transformer: `transformers3w: list[Transformer3W]`

Mirrors the pandapower `trafo3w` model, so the bridge is direct.

| Field | Type | Notes |
|---|---|---|
| `hv_bus`, `mv_bus`, `lv_bus` | Id | three distinct buses |
| `sn_hv_mva`, `sn_mv_mva`, `sn_lv_mva` | Positive | winding ratings |
| `vn_hv_kv`, `vn_mv_kv`, `vn_lv_kv` | Positive | rated voltages |
| `vk_hv_percent`, `vk_mv_percent`, `vk_lv_percent` | Positive | short-circuit voltage HV-MV, MV-LV, HV-LV (pandapower convention), each on the smaller of the two winding ratings |
| `vkr_hv_percent`, `vkr_mv_percent`, `vkr_lv_percent` | NonNeg | resistive parts, same pairs |
| `vk0_*_percent`, `vkr0_*_percent` | NonNeg or None | zero sequence, same pairs |
| `pfe_kw`, `i0_percent` | NonNeg, 0 | |
| `vector_group` | str, `"YNyn0d5"` | three windings, e.g. `YNyn0d11`, `Dyn11yn11` |
| `shift_mv_degree`, `shift_lv_degree` | float, 0 / 150 | |
| `tap_side` | `"hv" \| "mv" \| "lv" \| None`, `"hv"` | |
| `tap_neutral`, `tap_min`, `tap_max`, `tap_pos`, `tap_step_percent` | as Transformer2W | |
| `layout` | NodeLayout | |

Switch: `element_type` gains `"transformer3w"`; the switch bus must be one of its three buses.

## 2. Motors as fault sources: `motors: list[Motor]`

`Load(kind="motor")` stays (a load with no fault contribution, as today, except the ANSI path which already reads it). A `Motor` is a rotating machine that also feeds faults.

| Field | Type | Notes |
|---|---|---|
| `bus` | Id | |
| `kind` | `"induction" \| "synchronous"`, `"induction"` | |
| `pn_mech_mw` | Positive | rated mechanical output |
| `vn_kv` | Positive or None | default: bus voltage |
| `cos_phi`, `efficiency_percent` | (0,1], (0,100] | defaults 0.85, 95 |
| `loading_percent` | NonNeg, 100 | operating point for load flow |
| `lrc_pu` | Positive, 6.0 | induction: locked-rotor / rated current (IEC 60909 I_LR/I_rM) |
| `rx` | NonNeg or None | R/X at locked rotor; None = IEC 60909 defaults by size |
| `poles` | int or None | IEC 60909 m factor needs pole pairs (None = 2 pole pairs assumed, stated) |
| `xdss_pu`, `xdp_pu`, `xd_pu` | Positive or None | synchronous motors: subtransient, transient, synchronous reactance on the motor base |
| `hp_override` | Positive or None | ANSI size bracket override (else from `pn_mech_mw`) |
| `layout` | NodeLayout | |

Load flow: a PQ load of `pn_mech_mw * loading / efficiency` at `cos_phi`. IEC 60909: induction motors through pandapower `motor`; synchronous motors as a synchronous machine that feeds the maximum fault (needs `xdss_pu`; the study stops with a message without it). In the load flow both kinds are a fixed P and Q; a synchronous motor does not hold the voltage. ANSI C37.010: induction motors by size bracket (as `Load(kind="motor")` today), synchronous motors 1.0 first cycle / 1.5 interrupting.

## 3. Generator additions (all optional)

| Field | Notes |
|---|---|
| `xd_pu`, `xdp_pu` | synchronous and transient reactance (machine base): ANSI 30-cycle network, dynamics |
| `x2_pu`, `r2_pu` | negative sequence; default Z2 = Z1 = x''d (today's behaviour) |
| `x0_pu`, `r0_pu` | zero sequence of the machine |
| `neutral_earthing` | `"isolated" \| "solid" \| "impedance"`, default `"isolated"` (today's behaviour) |
| `earthing_r_ohm`, `earthing_x_ohm` | neutral impedance when `"impedance"` |
| `h_s`, `d_pu` | inertia constant (s, machine base) and damping: dynamics (today `machine_params` overrides) |
| `t_dp0_s`, `t_dpp0_s` | open-circuit time constants, for a future GENROU model |

## 4. Unbalanced loads (optional on `Load`)

| Field | Notes |
|---|---|
| `phases` | `"abc" \| "a" \| "b" \| "c" \| "ab" \| "bc" \| "ca"`, default `"abc"` |
| `connection` | `"wye" \| "delta"`, default `"wye"` |
| `p_a_mw`, `p_b_mw`, `p_c_mw`, `q_a_mvar`, `q_b_mvar`, `q_c_mvar` | per-phase values; when any is set, all six are used and `p_mw`/`q_mvar` must equal their sums (validator) |

Balanced studies use `p_mw`/`q_mvar` as today. The unbalanced load flow uses the per-phase values (or splits a single-phase load onto its phase).

## 5. Reliability data (optional on every element)

`_Element.reliability: ReliabilityData | None`

| Field | Notes |
|---|---|
| `failure_rate_per_year` | λ (lines: per year for the whole line, or `failure_rate_per_km_year`) |
| `failure_rate_per_km_year` | lines and cables only |
| `repair_time_h` | MTTR |
| `switching_time_h` | time to isolate and restore by switching |

`Load.customers: int | None` (number of customers served, for SAIFI/SAIDI). Pack catalogs may supply typical rates; the study states which values were defaulted.

## 6. DC systems

New lists, all default empty:

- `dc_buses: list[DcBus]`: `vn_v` (Positive), `layout`.
- `batteries: list[Battery]`: `dc_bus`, `chemistry` (`"lead_acid_vla" | "lead_acid_vrla" | "nicd" | "li_ion"`), `cells` (int), `capacity_ah` (C-rate capacity, see `capacity_rate_h`, default 8 h for lead-acid), `capacity_rate_h`, `v_cell_float`, `v_cell_end` (end-of-discharge volts per cell), `internal_r_mohm` (per cell, optional), `temperature_c` (design minimum, default 25), `aging_factor` (default 1.25), `design_margin` (default 1.10), `catalog_ref`.
- `chargers: list[Charger]`: `ac_bus` (AC Bus id), `dc_bus`, `rated_a`, `efficiency_percent`, `current_limit_percent` (default 110).
- `dc_loads: list[DcLoad]`: `dc_bus`, `kind` (`"continuous" | "momentary" | "noncontinuous"`), `duty_cycle: list[DutyStep]` with `start_min`, `duration_min`, `current_a` (or `power_w`; constant-power loads drawn as current at the minimum voltage).
- `dc_lines: list[DcLine]`: `from_dc_bus`, `to_dc_bus`, `length_m`, `r_ohm_per_km` (loop resistance is computed from both conductors), `max_i_a`.

DC elements reference DC buses only; a charger is the one link between an AC bus and a DC bus.

## 7. Earthing grids: `earthing_grids: list[EarthingGrid]`

For IEEE 80 design (mesh and step voltage), not just screening.

| Field | Notes |
|---|---|
| `bus` | AC bus whose earth-fault current the grid must carry |
| `length_m`, `width_m` | rectangular (or L-shaped later) grid |
| `spacing_m` | conductor spacing (equal in both directions; `nx`, `ny` derived) |
| `burial_depth_m` | default 0.5 |
| `conductor_mm2`, `conductor_material` | `"copper_annealed" | "copper_hard" | "steel_clad" ...` (IEEE 80 Table 1) |
| `rods`, `rod_length_m` | count around the perimeter |
| `soil_resistivity_ohm_m` | uniform soil (two-layer later) |
| `surface_layer_ohm_m`, `surface_layer_m` | crushed rock |
| `fault_duration_s` | shock duration |
| `body_weight_kg` | 50 or 70 |
| `split_factor` | Sf, share of the fault current that flows through the grid (default 1.0, stated) |

## 8. Results

`StudyResults` gains optional, additive fields only: `bus_results_3ph` (per-phase V and angle), `dc_results`, `reliability_results`, `earthing_results` as small typed models. Existing fields keep their meaning.

## 9. Interop

- PSS/E RAW: import and export three-winding transformers (five-line v36 records), induction machines as machine records where possible; the SEQ export adds generator zero sequence and earthing when set.
- pandapower bridge: `trafo3w`, `motor`, `asymmetric_load`, generator sequence data (`x0`, `r0`) where pandapower supports it.
- CGMES import: `PowerTransformer` with three ends → `Transformer3W`; `AsynchronousMachine` → `Motor`.
