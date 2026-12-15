"""PSS(R)E oracle runner: solve a .sav or .raw case in PSS(R)E, dump LF/IECS JSON + RAW.

Run with the PSS(R)E 36.7 Python interpreter (NOT the project venv):

    C:\\Python314\\python.exe psse_run.py savnw.sav psse_buses.json savnw.raw
    C:\\Python314\\python.exe psse_run.py case.raw lf.json --raw-in --iecs sc.json

PSS(R)E prints its banner and solve report to stdout; redirect to a log file
when calling this from scripts. Requires a PSS(R)E license (the local install
is a 50-bus starter license, plenty for <=50-bus corpus cases).
"""

import argparse
import json
import math
import os
import sys

PSSE_ROOT = r"C:\Program Files\PTI\PSSE36\36.7"
_IECS_OPTIONS = {
    "flt3ph": 1,
    "fltlg": 1,
    "cfactor": 0,
    "genxop": 0,
    "tpunty": 1,
    "lnchrg": 1,
    "shntop": 1,
    "loadop": 2,
    "brktim": 0.1,
}


def _init_psse_path() -> None:
    for name in ("PSSBIN", "PSSLIB", "PSSBIN32", "PSSPY314"):
        path = os.path.join(PSSE_ROOT, name)
        if os.path.isdir(path):
            try:
                os.add_dll_directory(path)
            except OSError:
                pass
    bin_dirs = os.pathsep.join(
        os.path.join(PSSE_ROOT, name) for name in ("PSSBIN", "PSSLIB", "PSSBIN32", "PSSPY314")
    )
    os.environ["PATH"] = bin_dirs + os.pathsep + os.environ.get("PATH", "")
    sys.path.insert(0, os.path.join(PSSE_ROOT, "PSSPY314"))


def _current_mag_ka(value: complex, scfmt: str, scunit: str, sbase: float, base_kv: float) -> float:
    mag = float(value.real) if str(scfmt).lower() == "polar" else abs(value)
    if str(scunit).lower() == "physical":
        return mag
    if base_kv <= 0:
        return 0.0
    return mag * sbase / (math.sqrt(3.0) * base_kv)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sav", help="Path to the .sav (or .raw with --raw-in) case")
    parser.add_argument("out_json", help="Where to write LF bus results JSON")
    parser.add_argument("out_raw", nargs="?", default=None, help="Optional RAW export path")
    parser.add_argument("--raw-in", action="store_true", help="Load input via psspy.read instead of psspy.case")
    parser.add_argument("--seq", default=None, help="Optional .seq file to load via psspy.resq")
    parser.add_argument("--iecs", default=None, help="Optional path to write IEC 60909 SC JSON")
    parser.add_argument("--fault", choices=("3ph", "2ph", "1ph"), default="3ph", help="IECS fault type")
    parser.add_argument("--tpunty", type=int, choices=(0, 1), default=None, help="Override IECS tpunty option (0=keep taps, 1=ignore taps)")
    parser.add_argument("--ansi", default=None, help="Optional path to write ANSI C37.010 (activity ANSI) JSON")
    parser.add_argument("--ansi-cpt", type=float, default=0.05, help="ANSI contact parting time in seconds (default 0.05 = 3 cycles at 60 Hz)")
    parser.add_argument("--ansi-decrement", choices=("local", "remote"), default="local", help="local = ac+dc decrement (ANSI tables 1-2); remote = dc only (table 3)")
    parser.add_argument("--ansi-reactance", choices=("subtransient", "transient", "synchronous"), default="subtransient", help="Machine reactance set for ANSI (OPTIONS(1)): subtransient X''d, transient X'd, synchronous Xd")
    parser.add_argument("--ansi-basis", choices=("total", "symmetrical"), default="total", help="Breaker rating basis")
    parser.add_argument("--no-flat", action="store_true", help="Start FNSL from the RAW bus voltages/angles instead of a flat start (needed across large three-winding phase shifts)")
    parser.add_argument("--sid", type=int, default=2400, help="psseinit max-bus sid (default 2400)")
    parser.add_argument("--flows", default=None, help="Optional path to write branch flow (MW/Mvar) JSON")
    args = parser.parse_args()

    out_json = os.path.abspath(args.out_json)
    out_raw = os.path.abspath(args.out_raw) if args.out_raw else None
    seq_path = os.path.abspath(args.seq) if args.seq else None
    iecs_out = os.path.abspath(args.iecs) if args.iecs else None
    flows_out = os.path.abspath(args.flows) if args.flows else None

    _init_psse_path()
    import psspy

    workdir = os.path.dirname(os.path.abspath(args.sav)) or "."
    os.chdir(workdir)
    case_name = os.path.basename(args.sav)

    checks = []
    ierr = psspy.psseinit(args.sid)
    checks.append(("psseinit", ierr))
    if args.raw_in:
        ierr = psspy.read(0, case_name)
        checks.append(("read", ierr))
    else:
        ierr = psspy.case(case_name)
        checks.append(("case", ierr))

    ierr = psspy.fnsl([0, 0, 0, 1, 1, 0 if args.no_flat else 1, 0])
    checks.append(("fnsl", ierr))

    ierr, numbers = psspy.abusint(-1, 1, "NUMBER")
    checks.append(("abusint NUMBER", ierr))
    ierr, base_kvs = psspy.abusreal(-1, 1, "BASE")
    checks.append(("abusreal BASE", ierr))
    ierr, volts_kv = psspy.abusreal(-1, 1, "KV")
    checks.append(("abusreal KV", ierr))
    ierr, angles = psspy.abusreal(-1, 1, "ANGLE")
    checks.append(("abusreal ANGLE", ierr))
    ierr, names = psspy.abuschar(-1, 1, "NAME")
    checks.append(("abuschar NAME", ierr))

    if out_raw:
        raw_name = os.path.basename(out_raw)
        ierr = psspy.rawd_2(0, 1, [0, 0, 0, 0, 0, 0, 0], 0, out_raw if os.path.dirname(out_raw) != workdir else raw_name)
        checks.append(("rawd_2", ierr))

    seq_loaded = False
    if seq_path:
        ierr = psspy.resq(seq_path)
        checks.append(("resq", ierr))
        seq_loaded = ierr == 0

    failed = [(name, code) for name, code in checks if code != 0]
    if failed:
        print("PSS(R)E steps failed:", failed, file=sys.stderr)
        return 1

    psse_version = [str(x).strip() for x in psspy.psseversion()[1:4]]
    buses = [
        {
            "number": int(num),
            "name": str(name).strip(),
            "base_kv": float(bkv),
            "kv": float(kv),
            "angle_deg": float(ang) * 180.0 / math.pi,
        }
        for num, name, bkv, kv, ang in zip(numbers[0], names[0], base_kvs[0], volts_kv[0], angles[0])
    ]

    # Branch flows (MW/Mvar) using aflowreal
    branch_flows = []
    if flows_out:
        ierr, from_nums = psspy.aflowint(-1, 1, 1, 1, "FROMNUMBER")
        checks.append(("aflowint FROMNUMBER", ierr))
        ierr, to_nums = psspy.aflowint(-1, 1, 1, 1, "TONUMBER")
        checks.append(("aflowint TONUMBER", ierr))
        ierr, ckts = psspy.aflowchar(-1, 1, 1, 1, "ID")
        checks.append(("aflowchar ID", ierr))
        ierr, p_from = psspy.aflowreal(-1, 1, 1, 1, "O_P")
        checks.append(("aflowreal O_P", ierr))
        ierr, q_from = psspy.aflowreal(-1, 1, 1, 1, "O_Q")
        checks.append(("aflowreal O_Q", ierr))
        # aflowreal exposes from-end flows only (O_P/O_Q); receiving-end
        # values are not available through this API, so p_to/q_to stay null.

        for f, t, ckt, pf, qf in zip(from_nums[0], to_nums[0], ckts[0], p_from[0], q_from[0]):
            branch_flows.append({
                "from_number": int(f),
                "to_number": int(t),
                "ckt": str(ckt).strip(),
                "p_from_mw": float(pf),
                "q_from_mvar": float(qf),
                "p_to_mw": None,
                "q_to_mvar": None,
            })
    payload = {
        "source_case": case_name,
        "source_sav": case_name,
        "input_kind": "raw" if args.raw_in else "sav",
        "psse_version": psse_version,
        "steps": {name: code for name, code in checks},
        "buses": buses,
    }
    if flows_out is not None:
        payload["branch_flows"] = branch_flows
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    print(f"Wrote {len(buses)} LF buses to {out_json}")
    if out_raw:
        print(f"RAW export: {out_raw}")
    if flows_out:
        with open(flows_out, "w", encoding="utf-8") as fh:
            json.dump({"branch_flows": branch_flows}, fh, indent=2)
        print(f"Wrote {len(branch_flows)} branch flows to {flows_out}")

    if iecs_out:
        import arrbox.iecs

        sbase = float(psspy.sysmva())
        iecs_opts = dict(_IECS_OPTIONS)
        if args.tpunty is not None:
            iecs_opts["tpunty"] = int(args.tpunty)
        iecs_opts.update({"flt3ph": 1, "fltll": int(args.fault == "2ph"), "fltlg": int(args.fault == "1ph")})
        robj = arrbox.iecs.iecs_currents(0, 1, **iecs_opts)
        if robj.ierr != 0:
            print(f"PSS(R)E iecs_currents failed with ierr={robj.ierr}", file=sys.stderr)
            return 1
        base_kv_map = {int(num): float(bkv) for num, bkv in zip(numbers[0], base_kvs[0])}
        scfmt = getattr(robj, "scfmt", "rectangular")
        scunit = getattr(robj, "scunit", "pu")
        sc_buses = []
        for idx, bus_num in enumerate(robj.fltbus):
            num = int(bus_num)
            bkv = base_kv_map.get(num, 0.0)
            f3 = robj.flt3ph[idx]
            ik3 = _current_mag_ka(f3.ia, scfmt, scunit, sbase, bkv)
            ip3 = _current_mag_ka(f3.ipb, scfmt, scunit, sbase, bkv)
            entry = {
                "number": num,
                "base_kv": bkv,
                "ik3_ka": ik3,
                "ip3_ka": ip3,
            }
            if getattr(robj, "fltll", None):
                f2 = robj.fltll[idx]
                entry["ik2_ka"] = _current_mag_ka(f2.ib, scfmt, scunit, sbase, bkv)
            if seq_loaded and getattr(robj, "fltlg", None):
                f1 = robj.fltlg[idx]
                entry["ik1_ka"] = _current_mag_ka(f1.ia, scfmt, scunit, sbase, bkv)
            sc_buses.append(entry)
        sc_payload = {
            "source_case": case_name,
            "input_kind": "raw" if args.raw_in else "sav",
            "seq_file": os.path.basename(seq_path) if seq_path else None,
            "psse_version": psse_version,
            "sbase_mva": sbase,
            "scunit": str(scunit),
            "scfmt": str(scfmt),
            "iecs_options": iecs_opts,
            "buses": sc_buses,
        }
        with open(iecs_out, "w", encoding="utf-8") as fh:
            json.dump(sc_payload, fh, indent=2)
        print(f"Wrote {len(sc_buses)} IECS buses to {iecs_out}")

    if args.ansi:
        ansi_out = os.path.abspath(args.ansi)
        rpt = os.path.join(workdir, "_ansi_report.txt")
        if os.path.exists(rpt):
            os.remove(rpt)
        bus_list = [int(n) for n in numbers[0]]
        nb = len(bus_list)
        options = [0, {"subtransient": 0, "transient": 1, "synchronous": 2}[args.ansi_reactance], 1 if args.ansi_decrement == "local" else 0, 5, 1 if args.ansi_basis == "symmetrical" else 0]
        values = [40.0, 80.0, 40.0, 80.0]
        psspy.report_output(2, rpt, [0, 0])
        ierr = psspy.ansi_3(options, values, nb, bus_list, [0] * nb, [1.0] * nb, [args.ansi_cpt] * nb, "")
        psspy.report_output(1, "", [0, 0])
        if ierr != 0:
            print(f"PSS(R)E ansi_3 failed with ierr={ierr}", file=sys.stderr)
            return 1
        base_kv_map = {int(num): float(bkv) for num, bkv in zip(numbers[0], base_kvs[0])}
        ansi_buses = []
        with open(rpt, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                fields = [f.strip() for f in line.split(",")]
                if len(fields) < 20 or not fields[0].isdigit():
                    continue
                num = int(fields[0])
                if num not in base_kv_map:
                    continue
                # 0 bus, 1 section, 2 name+basekv, 3 max V, 4 CPT, 5 3ph MVA, 6 3ph symm kA,
                # 7 3ph asym kA, 8 3ph X/R, 9 3ph factor, 10 LG symm, 11 LG asym, 12 LG X/R,
                # 13 LG factor, 14 LLG phase, 15 LLG 3I0, 16 Rpos, 17 Xpos, 18 Rzero, 19 Xzero (pu)
                def num_or_none(x):
                    try:
                        return float(x)
                    except ValueError:
                        return None
                ansi_buses.append({
                    "number": num,
                    "base_kv": base_kv_map[num],
                    "flt_mva": num_or_none(fields[5]),
                    "symm_ka": num_or_none(fields[6]),
                    "asym_ka": num_or_none(fields[7]),
                    "xr": num_or_none(fields[8]),
                    "mf": num_or_none(fields[9]),
                    "lg_symm_ka": num_or_none(fields[10]),
                    "lg_asym_ka": num_or_none(fields[11]),
                    "lg_xr": num_or_none(fields[12]),
                    "lg_mf": num_or_none(fields[13]),
                    "rpos_pu": num_or_none(fields[16]),
                    "xpos_pu": num_or_none(fields[17]),
                })
        os.remove(rpt)
        ansi_payload = {
            "source_case": case_name,
            "input_kind": "raw" if args.raw_in else "sav",
            "seq_file": os.path.basename(seq_path) if seq_path else None,
            "psse_version": psse_version,
            "sbase_mva": float(psspy.sysmva()),
            "ansi_options": {
                "activity": "ANSI (ansi_3)",
                "generator_reactance": args.ansi_reactance,
                "decrement": "local (ac+dc, tables 1-2)" if args.ansi_decrement == "local" else "remote (dc only, table 3)",
                "basis": args.ansi_basis,
                "contact_parting_s": args.ansi_cpt,
                "prefault_pu": 1.0,
                "r_from_x_divisors": values,
                "report": "R and X considered (option 4 = 5)",
            },
            "buses": ansi_buses,
        }
        with open(ansi_out, "w", encoding="utf-8") as fh:
            json.dump(ansi_payload, fh, indent=2)
        print(f"Wrote {len(ansi_buses)} ANSI buses to {ansi_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
