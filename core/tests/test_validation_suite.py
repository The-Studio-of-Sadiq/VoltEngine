"""Validation suite tests: parametrized corpus checks and runner/report behaviour."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from voltengine.validation.__main__ import main as validation_main
from voltengine.validation.cases import CASES, ValidationCase
from voltengine.validation.report import build_report_payload, generate_report, render_markdown
from voltengine.validation.runner import CaseResult, run_case


@pytest.mark.parametrize(
    "case",
    [pytest.param(case, id=case.id) for case in CASES if case.has_reference],
)
def test_validation_corpus_case_passes(case: ValidationCase):
    result = run_case(case)
    assert result.converged, result.messages
    assert result.n_compared > 0
    assert result.status == "PASS", f"{case.id}: {result.worst_summary} ({result.diagnosis})"


def test_all_registered_corpus_cases_have_references():
    assert all(case.has_reference for case in CASES)


def test_unbalanced_cases_registered():
    ids = {case.id for case in CASES}
    for net in ("savnw", "ieee14", "ieee30", "ieee39", "factory"):
        assert f"{net}_sc_2ph" in ids
        assert f"{net}_ansi_3ph" in ids
    for net in ("ieee14", "ieee30", "ieee39", "factory"):
        assert f"{net}_sc_1ph" in ids
        assert f"{net}_ansi_1ph" in ids
    assert "ansi_mf_sweep" in ids
    assert "ansi_motor_hand" in ids


def test_missing_reference_reports_no_reference_without_failing(tmp_path):
    base = CASES[0]
    missing_case = replace(base, id="missing_ref_case", reference_file=tmp_path / "absent.json")
    result = run_case(missing_case)
    assert result.status == "NO REFERENCE"
    assert result.n_compared == 0

    out_dir = tmp_path / "out"
    payload, md_path, json_path = generate_report(out_dir, cases=[missing_case])
    assert payload["summary"] == {"total": 1, "pass": 0, "fail": 0, "no_reference": 1}
    assert payload["convention_differences"] == []
    assert "NO REFERENCE" in md_path.read_text(encoding="utf-8")
    assert json.loads(json_path.read_text(encoding="utf-8"))["summary"]["no_reference"] == 1


def test_cli_exit_code_and_report_artifacts(tmp_path, monkeypatch):
    out_dir = tmp_path / "full_out"
    rc = validation_main(["--out", str(out_dir)])
    assert rc == 0
    md_path = out_dir / "REPORT.md"
    json_path = out_dir / "report.json"
    assert md_path.is_file()
    assert json_path.is_file()

    md_text = md_path.read_text(encoding="utf-8")
    assert "## Known convention differences vs PSS/E defaults" in md_text

    report_data = json.loads(json_path.read_text(encoding="utf-8"))
    assert report_data["summary"] == {
        "total": len(CASES),
        "pass": len(CASES),
        "fail": 0,
        "no_reference": 0,
    }
    conv = report_data["convention_differences"]
    assert [item["id"] for item in conv] == [
        "savnw_cos_phi",
        "ieee14_lv_cmax",
        "factory_pv_ratio_cmax",
    ]
    for item in conv:
        assert item["status"] == "INFO"
        assert item["worst_rel_delta"] is not None and item["worst_rel_delta"] > 0.02
        assert item["worst_element"]
        assert item["iec_60909_note"]

    # Any FAILing case causes non-zero exit code without altering INFO status handling
    import voltengine.validation.__main__ as main_mod

    failing_payload = build_report_payload(
        [
            CaseResult(
                case_id="synthetic_fail",
                title="Synthetic fail",
                study="short_circuit_iec",
                reference_source="test",
                status="FAIL",
                converged=True,
                n_compared=1,
                worst_summary="bad",
                tolerance_summary="2%",
            )
        ]
    )
    fail_out = tmp_path / "fail_out"
    monkeypatch.setattr(
        main_mod,
        "generate_report",
        lambda d: (
            failing_payload,
            d / "REPORT.md",
            d / "report.json",
        ),
    )
    fail_out.mkdir(parents=True, exist_ok=True)
    (fail_out / "REPORT.md").write_text(render_markdown(failing_payload), encoding="utf-8")
    (fail_out / "report.json").write_text(json.dumps(failing_payload), encoding="utf-8")
    assert validation_main(["--out", str(fail_out)]) == 1
