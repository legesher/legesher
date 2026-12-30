"""Guard for the way ``ci.yml`` shares the test suites out over jobs (CORE-3169).

The ``test`` job runs once per value of ``matrix.suite``, and every suite step
carries an ``if:`` that names the job it belongs to. That makes two silent
failures possible. A step whose ``if:`` names a value the matrix does not have
is skipped in every job, and a package whose tests no step runs is tested
nowhere; in both cases the run is green. This module reads the workflow and
the ``libs/`` tree and fails on either.

A third is a step that still runs but no longer counts: one with a wider
``if:``, a failure that is ignored, a platform left out of the matrix for one
suite, or a pytest option that selects, skips or stops tests. So the ``if:``
of every suite step must be one of two exact expressions, and the options
after ``pytest libs/<package>/tests/`` come from a short list below. A new
option is added to that list on purpose, in the same change.

It also holds the three lists of coverage reports together: the reports the
suite steps write, the ones the ``coverage`` job waits for, and the ones it
uploads.

It does not read pytest's own configuration. The number of tests each suite
prints in the run's summary is the check on what a package's settings
deselect.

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
_EXPRESSION = re.compile(r"\$\{\{.*?\}\}")

# The two conditions a suite step may have. The first step of a job runs when
# every step before it passed. A later one also runs after an earlier suite
# failed, so one red suite does not hide the others.
_FIRST = "matrix.suite == '{suite}'"
_LATER = "matrix.suite == '{suite}' && !cancelled() && steps.deps.outcome == 'success'"

# What may follow ``pytest libs/<package>/tests/``. ``-n`` takes one value.
_OPTIONS = (
    re.compile(r"-v"),
    re.compile(r"--cov=\w+"),
    re.compile(r"--cov-report=xml:coverage-[\w-]+\.xml"),
)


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


def _condition(step: dict[str, Any]) -> str:
    """A step's ``if:`` without its ``${{ }}`` and with single spaces."""
    text = str(step.get("if", "")).strip()
    if text.startswith("${{") and text.endswith("}}"):
        text = text[3:-2]
    return " ".join(text.split())


def _steps_of_a_suite() -> list[dict[str, Any]]:
    """Every step of the test job whose ``if:`` mentions ``matrix.suite``."""
    return [step for step in _test_steps() if "matrix.suite" in str(step.get("if", ""))]


def _step_name(step: dict[str, Any]) -> str:
    return step.get("name", "?")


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


@pytest.mark.parametrize("step", _test_steps(), ids=_step_name)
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


@pytest.mark.parametrize("step", _steps_of_a_suite(), ids=_step_name)
def test_a_suite_step_depends_on_nothing_but_its_suite(step: dict[str, Any]) -> None:
    allowed = sorted(
        shape.format(suite=suite)
        for suite in _matrix_suites()
        for shape in (_FIRST, _LATER)
    )
    assert _condition(step) in allowed, (
        f"step {step.get('name')!r} has if: {_condition(step)!r}. A suite step runs on every "
        f"platform and event its job runs on, so its if: is one of {allowed}"
    )


@pytest.mark.parametrize("suite", _matrix_suites())
def test_a_later_step_of_a_job_runs_after_an_earlier_suite_failed(suite: str) -> None:
    steps = [
        step
        for step in _steps_of_a_suite()
        if _SUITE_IN_IF.findall(str(step["if"])) == [suite]
    ]
    stopped = [
        step.get("name")
        for step in steps[1:]
        if _condition(step) != _LATER.format(suite=suite)
    ]
    assert not stopped, (
        f"in the {suite} job these steps are skipped once an earlier suite fails: {stopped}; "
        f"each needs if: {_LATER.format(suite=suite)!r}"
    )


def test_no_failure_in_the_test_job_is_ignored() -> None:
    job = _jobs()["test"]
    ignoring = [
        name
        for name, holder in [
            ("the job", job),
            *((step.get("name"), step) for step in job["steps"]),
        ]
        if "continue-on-error" in holder
    ]
    assert not ignoring, (
        f"continue-on-error on {ignoring} would let a failing suite leave the job green"
    )


def test_the_matrix_leaves_no_suite_out() -> None:
    matrix = _jobs()["test"]["strategy"]["matrix"]
    naming = [
        entry
        for key in ("exclude", "include")
        for entry in matrix.get(key, [])
        if "suite" in entry
    ]
    assert not naming, (
        f"matrix entries {naming} add or remove one suite on some platform; "
        "every suite runs wherever the test job runs"
    )


@pytest.mark.parametrize(
    ("package", "step"),
    _suite_steps(),
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_a_suite_step_passes_pytest_no_option_that_selects_or_stops_tests(
    package: str, step: dict[str, Any]
) -> None:
    run = _EXPRESSION.sub("EXPRESSION", step["run"])
    target = _PYTEST_TARGET.search(run)
    assert target is not None
    words = run[target.end() :].split()
    unknown = []
    while words:
        word = words.pop(0)
        if word == "-n" and words:
            words.pop(0)
        elif not any(option.fullmatch(word) for option in _OPTIONS):
            unknown.append(word)
    assert not unknown, (
        f"step {step.get('name')!r} runs libs/{package}/tests with {unknown}, which this guard "
        "does not know. An option that selects, skips or stops tests, or a shell operator that "
        "hides the exit code, loses tests without a red job. Add a harmless one to _OPTIONS."
    )


def test_the_collision_audit_runs_in_one_suite_job() -> None:
    steps = [
        step for step in _test_steps() if "audit_collisions.py" in step.get("run", "")
    ]
    assert len(steps) == 1, (
        f"the collision audit is run by {len(steps)} steps of the test job"
    )
    named = _SUITE_IN_IF.findall(str(steps[0].get("if", "")))
    assert len(named) == 1, (
        f"the collision audit must name exactly one matrix.suite in its if:, found {named}"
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


def test_coverage_comes_only_from_a_job_whose_suites_all_passed() -> None:
    keeping = [
        step
        for step in _test_steps()
        if str(step.get("uses", "")).startswith("actions/upload-artifact@")
    ]
    assert len(keeping) == 1, (
        f"{len(keeping)} steps of the test job keep coverage reports"
    )
    condition = _condition(keeping[0])
    assert not re.search(r"cancelled|always|failure", condition), (
        f"the step that keeps the coverage reports has if: {condition!r}, so it would also "
        "run after a suite failed and publish coverage from a red job"
    )

    upload = next(
        step
        for step in _jobs()["coverage"]["steps"]
        if step.get("name") == "Upload coverage reports to Codecov"
    )
    assert _condition(upload) == "steps.reports.outputs.complete == 'true'", (
        "the Codecov upload must wait for the complete set of reports"
    )
