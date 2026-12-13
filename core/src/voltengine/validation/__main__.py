"""CLI entry point: ``python -m voltengine.validation --out <dir>``."""

from __future__ import annotations

import argparse
from pathlib import Path

from voltengine.validation.report import generate_report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run VoltEngine validation suite and write report.")
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Output directory for REPORT.md and report.json",
    )
    args = parser.parse_args(argv)
    payload, md_path, json_path = generate_report(args.out)
    summary = payload["summary"]
    for case in payload["cases"]:
        print(
            f"[{case['status']:12s}] {case['case_id']:26s} "
            f"n={case['n_compared']:3d}  {case['worst_summary']}"
        )
    for item in payload.get("convention_differences") or []:
        rel = (
            f"{item['worst_rel_delta'] * 100.0:.3f}%"
            if item["worst_rel_delta"] is not None
            else "-"
        )
        print(
            f"[{item['status']:12s}] {item['case_id']:26s} "
            f"|rel| {rel} ({item['worst_element']})"
        )
    print(
        f"\nValidation summary: {summary['pass']} PASS, {summary['fail']} FAIL, "
        f"{summary['no_reference']} NO REFERENCE -> {md_path}, {json_path}"
    )
    return 1 if summary["fail"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
