"""Guard for the way ``ci.yml`` shares the test suites out over jobs (CORE-3169).

The ``test`` job runs once per value of ``matrix.suite``, and every suite step
carries an ``if:`` that names the job it belongs to. That makes two silent
failures possible. A step whose ``if:`` names a value the matrix does not have
is skipped in every job, and a package whose tests no step runs is tested
nowhere; in both cases the run is green. This module reads the workflow and
the ``libs/`` tree and fails on either.

It also holds the three lists of coverage reports together: the reports the
suite steps write, the ones the ``coverage`` job waits for, and the ones it
uploads.

Run with:  uv run pytest scripts/tests -q
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "ci.yml"

_SUITE_IN_IF = re.compile(r"matrix\.suite\s*==\s*'([^']*)'")
_PYTEST_TARGET = re.compile(r"\bpytest\s+libs/([\w-]+)/tests/?(?=\s|$)")
_COVERAGE_REPORT = re.compile(r"--cov-report=xml:(\S+)")


def _jobs() -> dict[str, Any]:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]


def _test_steps() -> list[dict[str, Any]]:
    return _jobs()["test"]["steps"]


def _matrix_suites() -> list[str]:
    return _jobs()["test"]["strategy"]["matrix"]["suite"]


def _suite_steps() -> list[tuple[str, dict[str, Any]]]:
    """Every step that runs a package's tests, with the package it runs."""
    found = []
    for step in _test_steps():
        match = _PYTEST_TARGET.search(step.get("run", ""))
        if match:
            found.append((match[1], step))
    return found


def _packages_with_tests() -> list[str]:
    """Python packages under ``libs/`` that have a ``tests`` directory."""
    return sorted(
        path.parent.name
        for path in REPO.glob("libs/*/tests")
        if (path.parent / "pyproject.toml").is_file()
    )


def test_the_tree_has_packages_to_check() -> None:
    assert len(_packages_with_tests()) >= 7, _packages_with_tests()


@pytest.mark.parametrize("package", _packages_with_tests())
def test_every_package_with_tests_is_run_by_exactly_one_step(package: str) -> None:
    steps = [step["name"] for name, step in _suite_steps() if name == package]
    assert len(steps) == 1, (
        f"libs/{package}/tests is run by {len(steps)} steps of the test job: {steps}"
    )


def test_no_step_runs_tests_of_a_package_that_is_not_there() -> None:
    unknown = sorted({name for name, _ in _suite_steps()} - set(_packages_with_tests()))
    assert not unknown, (
        f"steps run tests under libs/ for packages with no tests directory: {unknown}"
    )


@pytest.mark.parametrize("step", _test_steps(), ids=lambda step: step.get("name", "?"))
def test_a_step_names_only_a_suite_the_matrix_has(step: dict[str, Any]) -> None:
    named = _SUITE_IN_IF.findall(str(step.get("if", "")))
    unknown = sorted(set(named) - set(_matrix_suites()))
    assert not unknown, (
        f"step {step.get('name')!r} runs only for matrix.suite {unknown}, "
        f"which the matrix does not have ({_matrix_suites()}), so it never runs"
    )


@pytest.mark.parametrize(
    ("package", "step"),
    _suite_steps(),
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_every_suite_step_belongs_to_one_job(
    package: str, step: dict[str, Any]
) -> None:
    named = _SUITE_IN_IF.findall(str(step.get("if", "")))
    assert len(named) == 1, (
        f"step {step.get('name')!r} must name exactly one matrix.suite in its if:, found {named}; "
        "with none it runs in every job, and the package is tested once per job"
    )


@pytest.mark.parametrize("suite", _matrix_suites())
def test_every_matrix_suite_runs_at_least_one_package(suite: str) -> None:
    packages = [
        name
        for name, step in _suite_steps()
        if suite in _SUITE_IN_IF.findall(str(step.get("if", "")))
    ]
    assert packages, f"matrix.suite {suite!r} starts a job that runs no package's tests"


@pytest.mark.parametrize(
    ("package", "step"),
    _suite_steps(),
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_every_suite_writes_its_duration_to_the_job_summary(
    package: str, step: dict[str, Any]
) -> None:
    assert re.search(r"scripts/timed_suite\.py\s+\S+\s+--\s+pytest\b", step["run"]), (
        f"step {step.get('name')!r} runs libs/{package}/tests without scripts/timed_suite.py, "
        "so the job summary would not show its duration"
    )


def test_the_coverage_job_waits_for_and_uploads_every_report_the_suites_write() -> None:
    written = sorted(
        report
        for _, step in _suite_steps()
        for report in _COVERAGE_REPORT.findall(step["run"])
    )
    assert written, "no suite step writes a coverage report"

    steps = {
        step.get("id") or step.get("name"): step
        for step in _jobs()["coverage"]["steps"]
    }
    waited_for = sorted(steps["reports"]["env"]["REPORTS"].split())
    uploaded = sorted(
        steps["Upload coverage reports to Codecov"]["with"]["files"].split(",")
    )

    assert waited_for == written, (
        "the coverage job's REPORTS list differs from the reports the suite steps write"
    )
    assert uploaded == written, (
        "the Codecov upload's file list differs from the reports the suite steps write"
    )
