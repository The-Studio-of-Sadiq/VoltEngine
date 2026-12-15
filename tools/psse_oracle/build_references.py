"""Build VoltEngine validation reference JSONs from PSS(R)E oracle outputs.

Runs in the project ``.venv`` (Python 3.12) in two phases orchestrated by
``build_references.ps1``:

1. ``prepare --workdir <dir>`` exports each VoltEngine corpus grid to RAW
   plus bus-number metadata in ``<dir>``.
2. ``assemble --workdir <dir>`` reads PSS(R)E LF/IECS JSON outputs from
   ``<dir>``, maps bus numbers back to VoltGrid bus IDs, aligns LF angles
   to the slack bus, and writes derived numbers + provenance to
   ``core/src/voltengine/validation/references/<case>.json``.

Only derived numerical JSONs are written into the repository; PSS(R)E input
and intermediate files stay in the temporary workdir.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
from pathlib import Path

from voltengine.solvers.raw_export import _bus_numbers, write_raw_file, write_seq_file
from voltengine.validation.cases import (
    CASES,
    FACTORY_PSSE_DEFAULTS_REFERENCE,
    REFERENCES_DIR,
    SAVNW_RAW_PATH,
    load_factory_grid,
)

PSSE_SAVNW_SAV = Path(r"C:\Program Files\PTI\PSSE36\36.7\EXAMPLE\savnw.sav")

_PSSE_CASE_IDS = (
    "savnw_lf",
    "savnw_sc_3ph",
    "ieee14_lf",
    "ieee14_sc_3ph",
    "ieee30_lf",
    "ieee30_sc_3ph",
    "ieee39_lf",
    "ieee39_sc_3ph",
    "factory_sc_3ph",
    "savnw_sc_2ph", "ieee14_sc_2ph", "ieee30_sc_2ph", "ieee39_sc_2ph", "factory_sc_2ph",
    "trafo3w_lf",
    "factory_sc_1ph", "ieee14_sc_1ph", "ieee30_sc_1ph", "ieee39_sc_1ph",
    "savnw_ansi_3ph", "ieee14_ansi_3ph", "ieee30_ansi_3ph", "ieee39_ansi_3ph", "factory_ansi_3ph",
    "factory_ansi_2ph",
    "ansi_3w_3ph", "ansi_motors_momentary", "ansi_30cycle_delayed",
)


def prepare(workdir: Path, only: list[str] | None = None) -> int:
    workdir.mkdir(parents=True, exist_ok=True)
    case_by_id = {c.id: c for c in CASES}
    tasks = []
    for case_id in _PSSE_CASE_IDS:
        if only and case_id not in only:
            continue
        case = case_by_id[case_id]
        grid = case.grid_factory()
        bus_numbers = _bus_numbers(grid)
        bus_vn_kv = {bus.id: float(bus.vn_kv) for bus in grid.buses}
        slack_bus = case.slack_bus
        if slack_bus is None and grid.external_grids:
            slack_bus = grid.external_grids[0].bus

        raw_path = workdir / f"{case_id}.raw"
        seq_path = workdir / f"{case_id}.seq"
        lf_json = workdir / f"{case_id}_lf.json"
        iecs_json = workdir / f"{case_id}_iecs.json"
        ansi_json = workdir / f"{case_id}_ansi.json"
        meta_path = workdir / f"{case_id}_meta.json"

        if case.psse_source_kind == "savnw":
            use_raw_in = not PSSE_SAVNW_SAV.is_file()
            input_path = str(SAVNW_RAW_PATH if use_raw_in else PSSE_SAVNW_SAV)
            # savnw keeps PSS/E's own .sav for every fault type: it already
            # carries PSS/E's sequence data (negative sequence for 2ph).
            export_notes = []
        else:
            use_raw_in = True
            export_notes = write_raw_file(grid, raw_path)
            write_seq_file(
                grid,
                seq_path,
                transient_machine_reactance=(
                    str(case.extra.get("psse_ansi_reactance", "")) == "transient"
                ),
            )
            input_path = str(raw_path)

        meta = {
            "case_id": case_id,
            "out_filename": f"{case_id}.json",
            "study": case.study,
            "fault": case.extra.get("fault", "3ph"),
            "slack_bus": slack_bus,
            "reference_source": case.reference_source,
            "bus_numbers": bus_numbers,
            "bus_vn_kv": bus_vn_kv,
            "export_notes": export_notes,
            "use_raw_in": use_raw_in,
            "input_path": input_path,
            "lf_json": str(lf_json),
            "iecs_json": str(iecs_json) if case.study == "short_circuit_iec" else None,
            "ansi_json": str(ansi_json) if case.study == "short_circuit_ansi" else None,
            "seq_path": (
                str(seq_path)
                if case.psse_source_kind != "savnw"
                and (
                    (case.study == "short_circuit_iec" and case.id.endswith(("_1ph", "_2ph")))
                    or case.study == "short_circuit_ansi"
                )
                else None
            ),
            "iecs_options": dict(case.extra.get("psse_iecs_options") or {}),
            "no_flat": bool(case.extra.get("psse_no_flat", False)),
            "ansi_options": (
                {
                    "cpt": float(case.extra.get("contact_parting_s", 0.05)),
                    "decrement": str(case.extra.get("decrement_mode", "local")),
                    "basis": str(case.extra.get("basis", "total")),
                    "reactance": str(case.extra.get("psse_ansi_reactance", "subtransient")),
                    "ll_from_3ph": bool(case.extra.get("psse_ll_from_3ph", False)),
                }
                if case.study == "short_circuit_ansi"
                else None
            ),
        }
        meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        tasks.append(meta)

    # Extra informational reference: full factory grid solved with PSS(R)E default options
    if only and "factory_sc_3ph_psse_defaults" not in only:
        return _write_manifest(workdir, tasks)
    factory_grid = load_factory_grid()
    factory_nums = _bus_numbers(factory_grid)
    factory_raw = workdir / "factory_sc_3ph_psse_defaults.raw"
    factory_notes = write_raw_file(factory_grid, factory_raw)
    factory_meta = {
        "case_id": "factory_sc_3ph_psse_defaults",
        "out_filename": FACTORY_PSSE_DEFAULTS_REFERENCE.name,
        "study": "short_circuit_iec",
        "slack_bus": factory_grid.external_grids[0].bus if factory_grid.external_grids else None,
        "reference_source": (
            "PSS/E Xplore 36.7.1 IECS on RAW exported from examples/factory_substation.volt.json "
            "with default harness options (cfactor=0, genxop=0, tpunty=1, lnchrg=1, shntop=1, loadop=2)"
        ),
        "bus_numbers": factory_nums,
        "bus_vn_kv": {bus.id: float(bus.vn_kv) for bus in factory_grid.buses},
        "export_notes": factory_notes,
        "use_raw_in": True,
        "input_path": str(factory_raw),
        "lf_json": str(workdir / "factory_sc_3ph_psse_defaults_lf.json"),
        "iecs_json": str(workdir / "factory_sc_3ph_psse_defaults_iecs.json"),
        "iecs_options": {"tpunty": 1},
    }
    (workdir / "factory_sc_3ph_psse_defaults_meta.json").write_text(
        json.dumps(factory_meta, indent=2), encoding="utf-8"
    )
    tasks.append(factory_meta)

    return _write_manifest(workdir, tasks)


def _write_manifest(workdir: Path, tasks: list) -> int:
    manifest = workdir / "manifest.json"
    manifest.write_text(json.dumps(tasks, indent=2), encoding="utf-8")
    print(f"Prepared {len(tasks)} PSS(R)E oracle task(s) in {workdir}")
    return 0


def assemble(workdir: Path, out_dir: Path) -> int:
    manifest_path = workdir / "manifest.json"
    tasks = json.loads(manifest_path.read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    written = 0

    for meta in tasks:
        case_id = meta["case_id"]
        study = meta["study"]
        num_to_id = {int(num): bus_id for bus_id, num in meta["bus_numbers"].items()}
        bus_vn_kv = meta["bus_vn_kv"]
        slack_bus = meta.get("slack_bus")

        if study == "load_flow":
            lf_path = Path(meta["lf_json"])
            if not lf_path.is_file():
                print(f"SKIP {case_id}: missing {lf_path}")
                continue
            psse = json.loads(lf_path.read_text(encoding="utf-8"))
            raw_buses = {}
            for entry in psse["buses"]:
                bus_id = num_to_id.get(int(entry["number"]))
                if bus_id is None:
                    continue
                vn = float(bus_vn_kv[bus_id])
                raw_buses[bus_id] = {
                    "vm_pu": float(entry["kv"]) / vn if vn > 0 else 0.0,
                    "va_degree": float(entry["angle_deg"]),
                }
            slack_shift = raw_buses[slack_bus]["va_degree"] if slack_bus in raw_buses else 0.0
            buses = {
                bus_id: {
                    "vm_pu": vals["vm_pu"],
                    "va_degree": vals["va_degree"] - slack_shift,
                }
                for bus_id, vals in sorted(raw_buses.items())
            }
            ref = {
                "case_id": case_id,
                "study": "load_flow",
                "slack_bus": slack_bus,
                "provenance": {
                    "tool": "PSS/E Xplore",
                    "version": ".".join(psse.get("psse_version", [])),
                    "source": meta["reference_source"],
                    "input_kind": psse.get("input_kind"),
                    "date": today,
                },
                "buses": buses,
            }
        elif study == "short_circuit_iec":
            iecs_path = Path(meta["iecs_json"])
            if not iecs_path.is_file():
                print(f"SKIP {case_id}: missing {iecs_path}")
                continue
            psse = json.loads(iecs_path.read_text(encoding="utf-8"))
            buses = {}
            for entry in psse["buses"]:
                bus_id = num_to_id.get(int(entry["number"]))
                if bus_id is None:
                    continue
                item = {
                    "base_kv": float(entry["base_kv"]),
                    "ik3_ka": float(entry["ik3_ka"]),
                    "ip3_ka": float(entry["ip3_ka"]),
                }
                if entry.get("ik1_ka") is not None:
                    item["ik1_ka"] = float(entry["ik1_ka"])
                if entry.get("ik2_ka") is not None:
                    item["ik2_ka"] = float(entry["ik2_ka"])
                buses[bus_id] = item
            buses = dict(sorted(buses.items()))
            ref = {
                "case_id": case_id,
                "study": "short_circuit_iec",
                "provenance": {
                    "tool": "PSS/E Xplore",
                    "version": ".".join(psse.get("psse_version", [])),
                    "source": meta["reference_source"],
                    "input_kind": psse.get("input_kind"),
                    "sbase_mva": psse.get("sbase_mva"),
                    "iecs_options": psse.get("iecs_options"),
                    "date": today,
                },
                "buses": buses,
            }
        elif study == "short_circuit_ansi":
            ansi_path = Path(meta["ansi_json"])
            if not ansi_path.is_file():
                print(f"SKIP {case_id}: missing {ansi_path}")
                continue
            psse = json.loads(ansi_path.read_text(encoding="utf-8"))
            buses = {}
            for entry in psse["buses"]:
                bus_id = num_to_id.get(int(entry["number"]))
                if bus_id is None:
                    continue
                buses[bus_id] = {
                    k: entry[k]
                    for k in (
                        "base_kv",
                        "flt_mva",
                        "symm_ka",
                        "asym_ka",
                        "xr",
                        "mf",
                        "lg_symm_ka",
                        "lg_asym_ka",
                        "lg_xr",
                        "lg_mf",
                        "rpos_pu",
                        "xpos_pu",
                    )
                    if k in entry
                }
            if (meta.get("ansi_options") or {}).get("ll_from_3ph"):
                # PSS/E ansi_3 has no line-to-line columns (fixed 3ph/LG/LLG
                # report); derive the LL reference from its 3ph duty scaled by
                # sqrt(3)/2 (exact for Z2=Z1), X/R and factor unchanged.
                for entry in buses.values():
                    for key in ("flt_mva", "symm_ka", "asym_ka"):
                        if entry.get(key) is not None:
                            entry[key] = entry[key] * math.sqrt(3.0) / 2.0
            if (meta.get("ansi_options") or {}).get("reactance") == "transient":
                # PSS/E transient-reactance duty is the reference for
                # VoltEngine's 30-cycle delayed network.
                for entry in buses.values():
                    entry["delayed_sym_ka"] = entry.get("symm_ka")
                    entry["delayed_xr"] = entry.get("xr")
            buses = dict(sorted(buses.items()))
            ref = {
                "case_id": case_id,
                "study": "short_circuit_ansi",
                "provenance": {
                    "tool": "PSS/E Xplore",
                    "version": ".".join(psse.get("psse_version", [])),
                    "source": meta["reference_source"],
                    "input_kind": psse.get("input_kind"),
                    "sbase_mva": psse.get("sbase_mva"),
                    "ansi_options": psse.get("ansi_options"),
                    **(
                        {"ll_from_3ph": "symm/asym/MVA scaled by sqrt(3)/2 from PSS/E ansi_3 3ph duty (ansi_3 has no LL columns); xr/mf unchanged"}
                        if (meta.get("ansi_options") or {}).get("ll_from_3ph")
                        else {}
                    ),
                    "precision": "PSS/E report rounding: kA 3 decimals, X/R 2 decimals, factor 3 decimals",
                    "date": today,
                },
                "buses": buses,
            }
        else:
            continue

        dest = out_dir / meta.get("out_filename", f"{case_id}.json")
        dest.write_text(json.dumps(ref, indent=2) + "\n", encoding="utf-8")
        written += 1
        print(f"Wrote {dest} ({len(ref['buses'])} buses)")

    print(f"Assembled {written} reference JSON(s) into {out_dir}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_prep = sub.add_parser("prepare", help="Export RAW files and metadata to workdir")
    p_prep.add_argument("--workdir", type=Path, required=True)
    p_prep.add_argument("--only", nargs="*", default=None, help="Case ids to prepare (default: all)")

    p_asm = sub.add_parser("assemble", help="Assemble reference JSONs from PSS(R)E outputs")
    p_asm.add_argument("--workdir", type=Path, required=True)
    p_asm.add_argument("--out", type=Path, default=REFERENCES_DIR)

    args = parser.parse_args()
    if args.cmd == "prepare":
        return prepare(args.workdir, args.only)
    return assemble(args.workdir, args.out)


if __name__ == "__main__":
    raise SystemExit(main())
