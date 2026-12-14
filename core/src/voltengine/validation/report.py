"""Generate Markdown (REPORT.md) and JSON (report.json) validation reports."""

from __future__ import annotations

import datetime as dt
import json
import subprocess
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pandapower as pp

from voltengine import __version__ as VOLTENGINE_VERSION
from voltengine.validation.cases import CASES, REPO_ROOT
from voltengine.validation.runner import (
    CaseResult,
    ConventionDifferenceRow,
    run_all,
    run_convention_differences,
)


def _git_sha() -> str:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except OSError:
        pass
    return "unknown"


def _fmt_val(value: float | None) -> str:
    if value is None:
        return "-"
    if value == 0.0:
        return "0"
    if abs(value) >= 1e-3 and abs(value) < 1e4:
        return f"{value:.6f}".rstrip("0").rstrip(".")
    return f"{value:.3e}"


def _fmt_rel(rel: float | None) -> str:
    if rel is None:
        return "-"
    return f"{rel * 100.0:.3f}%"


def build_report_payload(
    results: list[CaseResult],
    convention_differences: list[ConventionDifferenceRow] | None = None,
) -> dict[str, Any]:
    """Build the JSON-serializable report dictionary."""
    counts = {
        "total": len(results),
        "pass": sum(1 for r in results if r.status == "PASS"),
        "fail": sum(1 for r in results if r.status == "FAIL"),
        "no_reference": sum(1 for r in results if r.status == "NO REFERENCE"),
    }
    return {
        "voltengine_version": VOLTENGINE_VERSION,
        "git_sha": _git_sha(),
        "pandapower_version": pp.__version__,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "summary": counts,
        "cases": [asdict(r) for r in results],
        "convention_differences": [asdict(item) for item in (convention_differences or [])],
    }


def render_markdown(payload: dict[str, Any]) -> str:
    """Render REPORT.md from a report payload."""
    lines: list[str] = []
    summary = payload["summary"]
    lines.append("# VoltEngine Validation Report")
    lines.append("")
    lines.append(
        f"- **VoltEngine:** `{payload['voltengine_version']}` (git `{payload['git_sha']}`)"
    )
    lines.append(f"- **pandapower:** `{payload['pandapower_version']}`")
    lines.append(f"- **Generated (UTC):** `{payload['generated_at']}`")
    lines.append(
        f"- **Summary:** {summary['pass']} PASS, {summary['fail']} FAIL, "
        f"{summary['no_reference']} NO REFERENCE ({summary['total']} total)"
    )
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append("| case | study | reference source | n compared | worst delta | tolerance | status |")
    lines.append("|---|---|---|---:|---|---|---|")
    for case in payload["cases"]:
        lines.append(
            f"| `{case['case_id']}` | `{case['study']}` | {case['reference_source']} | "
            f"{case['n_compared']} | {case['worst_summary']} | {case['tolerance_summary']} | "
            f"**{case['status']}** |"
        )
    lines.append("")
    conv_diffs = payload.get("convention_differences") or []
    if conv_diffs:
        lines.append("## Known convention differences vs PSS/E defaults")
        lines.append("")
        lines.append(
            "Informational live runs comparing VoltEngine with its own defaults against "
            "PSS/E defaults (`INFO` only, never counted as `FAIL`)."
        )
        lines.append("")
        lines.append(
            "| case | convention difference | worst rel delta | where | status | IEC 60909 assessment |"
        )
        lines.append("|---|---|---:|---|---|---|")
        for item in conv_diffs:
            lines.append(
                f"| `{item['case_id']}` | {item['difference']} | "
                f"{_fmt_rel(item['worst_rel_delta'])} | `{item['worst_element']}` | "
                f"**{item['status']}** | {item['iec_60909_note']} |"
            )
        lines.append("")
    lines.append("## Per-case detail")
    lines.append("")
    for case in payload["cases"]:
        lines.append(f"### `{case['case_id']}` — {case['title']} ({case['status']})")
        lines.append("")
        lines.append(f"- **Study:** `{case['study']}`")
        lines.append(f"- **Reference:** {case['reference_source']}")
        if case.get("provenance"):
            prov = case["provenance"]
            prov_bits = [f"{k}={v}" for k, v in prov.items() if k != "source"]
            if prov_bits:
                lines.append(f"- **Provenance:** {', '.join(prov_bits)}")
        if case.get("diagnosis"):
            lines.append(f"- **Diagnosis:** {case['diagnosis']}")
        if case.get("messages"):
            lines.append(f"- **Messages:** {'; '.join(case['messages'])}")
        lines.append("")
        rows = case.get("rows", [])
        if not rows:
            lines.append("_No compared rows._")
            lines.append("")
            continue
        lines.append("| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |")
        lines.append("|---|---|---:|---:|---:|---:|---|---|")
        for row in rows:
            tol_str = (
                f"{row['tolerance'] * 100:g}% rel"
                if row["tolerance_kind"] == "rel"
                else f"{row['tolerance']:g} kA abs (reference 0: no zero-seq path)"
                if row["tolerance_kind"] == "abs-floor"
                else f"{row['tolerance']:g} abs"
            )
            lines.append(
                f"| `{row['element']}` | `{row['quantity']}` | "
                f"{_fmt_val(row['voltengine_value'])} | {_fmt_val(row['reference_value'])} | "
                f"{_fmt_val(row['abs_delta'])} | {_fmt_rel(row['rel_delta'])} | "
                f"{tol_str} | {'PASS' if row['passed'] else 'FAIL'} |"
            )
        lines.append("")
    return "\n".join(lines)


def generate_report(out_dir: str | Path, cases=CASES) -> tuple[dict[str, Any], Path, Path]:
    """Run validation cases and write REPORT.md + report.json to ``out_dir``."""
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    results = run_all(cases)
    conv_diffs = run_convention_differences({case.id for case in cases})
    payload = build_report_payload(results, convention_differences=conv_diffs)
    md_path = target / "REPORT.md"
    json_path = target / "report.json"
    md_path.write_text(render_markdown(payload), encoding="utf-8")
    json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload, md_path, json_path
