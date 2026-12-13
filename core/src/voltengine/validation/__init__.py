"""Automated validation suite comparing VoltEngine against PSS(R)E and analytical benchmarks."""

from voltengine.validation.cases import CASES, ValidationCase, get_case, with_typical_sc_data
from voltengine.validation.report import generate_report, render_markdown
from voltengine.validation.runner import (
    CaseResult,
    ConventionDifferenceRow,
    QuantityRow,
    run_all,
    run_case,
    run_convention_differences,
)

__all__ = [
    "CASES",
    "CaseResult",
    "ConventionDifferenceRow",
    "QuantityRow",
    "ValidationCase",
    "generate_report",
    "get_case",
    "render_markdown",
    "run_all",
    "run_case",
    "run_convention_differences",
    "with_typical_sc_data",
]
