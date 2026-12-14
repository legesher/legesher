"""The gate: every runnable story has a reproduction record that meets the policy.

The record (docs/stories/<id>/reproduced.json) comes from reproduce_stories.py, which
runs each language's copied code with the released Legesher. These tests make no
network calls; they fail when a record is missing, or when it shows Arabic, English
or Spanish failing on a Python (unless ledgered in KNOWN_FAILURES with a ticket, as
strict xfail) or any language matching nowhere.

A language whose copy text or expected output changed since the run (a pack change,
say) is not a failure: only the next release can be run on the new text, so a pull
request could never fix it. The page data drops that language's results (see
story_payload) and this file warns, naming the languages and the re-run to do once
the change is released.

A supported Python newer than every Python the record was run on (a pack tier added
since) is the same case: no released version has it yet. The page data has no result
for that Python and this file warns, naming it. Every other supported Python is
still held to the policy, one the run left out included.
"""

import json
import sys
import warnings
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO_ROOT = SCRIPTS.parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "tests"))
from _story_fixtures import copy_story  # noqa: E402
from generate_snippets import load_packs  # noqa: E402
from reproduce_stories import FULL_SUPPORT, KNOWN_FAILURES, supported_pythons  # noqa: E402
from stories import (  # noqa: E402
    RECORD_FILE,
    language_digests,
    load_stories,
    load_story,
    read_record,
    runs_on,
    story_variants,
    unchecked_languages,
    unchecked_pythons,
)

RUNNABLE = [
    s for s in load_stories(REPO_ROOT / "docs" / "stories") if s.surface != "editor"
]
RERUN = "re-run: uv run python docs/scripts/reproduce_stories.py --legesher <released version> --story {id}"


@pytest.fixture(scope="module")
def bundles():
    return load_packs()


@pytest.mark.parametrize("story", RUNNABLE, ids=lambda s: s.id)
def test_story_has_a_record(story, bundles):
    record = read_record(story)
    assert record is not None, (
        f"stories/{story.id}: no reproduced.json; " + RERUN.format(id=story.id)
    )
    _warn_if_unchecked(
        story, record, story_variants(story, bundles), supported_pythons(REPO_ROOT)
    )


def _warn_if_unchecked(story, record, variants, supported):
    """Warn when the record's run did not see the current text or Pythons, naming
    each changed language and each supported Python the record was never run on."""
    unchecked = unchecked_languages(record, variants) + [
        f"Python {python}" for python in unchecked_pythons(record, supported)
    ]
    if unchecked or set(record["python"]) != set(supported):
        warnings.warn(
            f"stories/{story.id}: not checked against the current text or Pythons "
            f"({', '.join(unchecked) or 'Python list'}); the page shows no result for "
            "them until the next release is run; " + RERUN.format(id=story.id),
            stacklevel=2,
        )


def _full_support_cases(stories=RUNNABLE, supported=None):
    """(story, lang, python) for every page language on every supported Python; a
    ledgered known failure is strict-xfail with its ticket, so it fails once fixed.
    A supported Python newer than every Python in the story's record has no case:
    test_story_has_a_record warns about it. A story with no record keeps every
    case, and each fails."""
    if supported is None:
        supported = supported_pythons(REPO_ROOT)
    cases = []
    for story in stories:
        ledger = KNOWN_FAILURES.get(story.id, {})
        record = read_record(story)
        never_run = unchecked_pythons(record, supported) if record else []
        for lang in FULL_SUPPORT:
            for python in supported:
                if python in never_run:
                    continue
                ticket = ledger.get(lang, {}).get(python)
                marks = (
                    [pytest.mark.xfail(strict=True, reason=f"{ticket}: known failure")]
                    if ticket
                    else []
                )
                cases.append(
                    pytest.param(
                        story,
                        lang,
                        python,
                        marks=marks,
                        id=f"{story.id}-{lang}-{python}",
                    )
                )
    return cases


@pytest.mark.parametrize(("story", "lang", "python"), _full_support_cases())
def test_page_language_matches_on_every_python(story, lang, python):
    record = read_record(story)
    assert record is not None, f"stories/{story.id}: no reproduced.json"
    status = record["results"].get(lang, {}).get(python)
    assert status == "match", (
        f"stories/{story.id}: {lang} on Python {python} is {status}"
    )


@pytest.mark.parametrize("story", RUNNABLE, ids=lambda s: s.id)
def test_every_language_matches_somewhere(story):
    record = read_record(story)
    assert record is not None, f"stories/{story.id}: no reproduced.json"
    nowhere = sorted(lang for lang in record["results"] if not runs_on(record, lang))
    assert not nowhere, (
        f"stories/{story.id}: matches on no Python: {', '.join(nowhere)}"
    )


# The gate's own rules, on a copy of the fixture story with a record written for it.


def _recorded(tmp_path, bundles, pythons, name="recorded"):
    """A fixture story whose record says every language matched on pythons."""
    story = load_story(copy_story(tmp_path, name))
    variants = story_variants(story, bundles)
    record = {
        "story": story.id,
        "legesher": "0.25.1",
        "checked": "2026-11-17",
        "digests": language_digests(variants),
        "python": list(pythons),
        "results": {lang: dict.fromkeys(pythons, "match") for lang in variants},
        "details": {},
    }
    _write(story, record)
    return story, variants, record


def _write(story, record):
    (story.path / RECORD_FILE).write_text(json.dumps(record), encoding="utf-8")


def _cells(cases):
    return [(lang, python) for _, lang, python in (case.values for case in cases)]


def test_a_python_added_since_the_run_warns_and_has_no_case(tmp_path, bundles):
    """A new pack tier is a Python no released version was run on: the gate names
    it and the re-run, and holds the record only to the Pythons it was run on."""
    story, variants, record = _recorded(tmp_path, bundles, ["3.13", "3.14"])
    supported = ["3.13", "3.14", "3.15"]
    assert unchecked_pythons(record, supported) == ["3.15"]
    assert _cells(_full_support_cases([story], supported)) == [
        (lang, python) for lang in FULL_SUPPORT for python in ("3.13", "3.14")
    ]
    with pytest.warns(
        UserWarning,
        match=r"^stories/recorded: not checked .*\(Python 3\.15\); the page shows no "
        r"result .*re-run: .* --story recorded$",
    ):
        _warn_if_unchecked(story, record, variants, supported)


def test_the_warning_names_changed_languages_and_new_pythons_together(
    tmp_path, bundles
):
    story, variants, record = _recorded(tmp_path, bundles, ["3.13"])
    record["digests"]["ar"] = "0" * 64
    with pytest.warns(UserWarning, match=r"\(ar, Python 3\.14, Python 3\.15\)"):
        _warn_if_unchecked(story, record, variants, ["3.13", "3.14", "3.15"])


def test_a_python_dropped_since_the_run_warns_and_has_no_case(tmp_path, bundles):
    story, variants, record = _recorded(tmp_path, bundles, ["3.12", "3.13"])
    assert unchecked_pythons(record, ["3.13"]) == []
    assert _cells(_full_support_cases([story], ["3.13"])) == [
        (lang, "3.13") for lang in FULL_SUPPORT
    ]
    with pytest.warns(UserWarning, match=r"\(Python list\)"):
        _warn_if_unchecked(story, record, variants, ["3.13"])


def test_a_record_of_the_current_text_and_pythons_does_not_warn(tmp_path, bundles):
    story, variants, record = _recorded(tmp_path, bundles, ["3.13", "3.14"])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        _warn_if_unchecked(story, record, variants, ["3.13", "3.14"])


@pytest.mark.parametrize("lang", FULL_SUPPORT)
def test_a_python_the_record_was_run_on_still_fails_on_a_bad_or_missing_result(
    lang, tmp_path, bundles
):
    """Only a Python newer than the record's run is left to the warning. One the
    record lists must match, even while another Python waits for its first run."""
    story, _, record = _recorded(tmp_path, bundles, ["3.13", "3.14"])
    record["results"][lang]["3.13"] = "error"
    del record["results"][lang]["3.14"]
    _write(story, record)
    cells = _cells(_full_support_cases([story], ["3.13", "3.14", "3.15"]))
    assert (lang, "3.13") in cells and (lang, "3.14") in cells
    assert (lang, "3.15") not in cells
    with pytest.raises(AssertionError, match=rf"{lang} on Python 3\.13 is error"):
        test_page_language_matches_on_every_python(story, lang, "3.13")
    with pytest.raises(AssertionError, match=rf"{lang} on Python 3\.14 is None"):
        test_page_language_matches_on_every_python(story, lang, "3.14")


def test_a_python_the_run_left_out_keeps_its_case_and_fails(tmp_path, bundles):
    """A record that skips an older Python is a partial run, not a new tier: that
    Python keeps its cases, which fail, and its ledgered failures stay in force."""
    story, variants, record = _recorded(tmp_path, bundles, ["3.12", "3.14"])
    supported = ["3.11", "3.12", "3.13", "3.14", "3.15"]
    assert unchecked_pythons(record, supported) == ["3.15"]
    assert _cells(_full_support_cases([story], supported)) == [
        (lang, python)
        for lang in FULL_SUPPORT
        for python in ("3.11", "3.12", "3.13", "3.14")
    ]
    for python in ("3.11", "3.13"):
        with pytest.raises(AssertionError, match=rf"ar on Python {python} is None"):
            test_page_language_matches_on_every_python(story, "ar", python)
    with pytest.warns(UserWarning, match=r"\(Python 3\.15\)"):
        _warn_if_unchecked(story, record, variants, supported)


def test_releases_compare_as_numbers_and_an_empty_record_names_no_new_python():
    """3.10 is newer than 3.9, which text order gets backwards. A record that was
    run on no Python has no newest one, so nothing counts as added since."""
    assert unchecked_pythons({"python": ["3.9"]}, ["3.9", "3.10"]) == ["3.10"]
    assert unchecked_pythons({"python": ["3.9", "3.10"]}, ["3.9", "3.10", "3.11"]) == [
        "3.11"
    ]
    assert unchecked_pythons({"python": ["3.10"]}, ["3.9", "3.10"]) == []
    assert unchecked_pythons({"python": []}, ["3.13", "3.14"]) == []


def test_a_record_of_the_same_pythons_in_another_order_does_not_warn(tmp_path, bundles):
    story, variants, record = _recorded(tmp_path, bundles, ["3.14", "3.13"])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        _warn_if_unchecked(story, record, variants, ["3.13", "3.14"])


def test_the_record_test_itself_raises_the_warning(tmp_path, bundles, monkeypatch):
    """The warning is wired into the gate, not only into its helper."""
    story, _, _ = _recorded(tmp_path, bundles, ["3.13", "3.14"])
    monkeypatch.setattr(
        sys.modules[__name__], "supported_pythons", lambda _: ["3.13", "3.14", "3.15"]
    )
    with pytest.warns(UserWarning, match=r"stories/recorded: .*\(Python 3\.15\)"):
        test_story_has_a_record(story, bundles)


def test_a_story_without_a_record_keeps_a_case_for_every_supported_python(tmp_path):
    story = load_story(copy_story(tmp_path, "unrecorded"))
    supported = ["3.13", "3.14"]
    assert _cells(_full_support_cases([story], supported)) == [
        (lang, python) for lang in FULL_SUPPORT for python in supported
    ]
    with pytest.raises(AssertionError, match=r"stories/unrecorded: no reproduced"):
        test_page_language_matches_on_every_python(story, "ar", "3.13")


def test_a_ledgered_failure_stays_strict_xfail_on_a_python_the_record_has(
    tmp_path, bundles, monkeypatch
):
    story, _, _ = _recorded(tmp_path, bundles, ["3.13", "3.14"])
    monkeypatch.setitem(
        KNOWN_FAILURES, story.id, {"ar": {"3.13": "CORE-2192", "3.15": "CORE-2192"}}
    )
    cases = _full_support_cases([story], ["3.13", "3.14", "3.15"])
    marks = {
        (lang, python): case.marks
        for case, (lang, python) in zip(cases, _cells(cases), strict=True)
    }
    assert ("ar", "3.15") not in marks and not marks["ar", "3.14"]
    (xfail,) = marks["ar", "3.13"]
    assert xfail.name == "xfail" and xfail.kwargs["strict"] is True
    assert xfail.kwargs["reason"].startswith("CORE-2192")
