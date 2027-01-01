"""The mechanical gate on a review pull request (CORE-2508).

The gate runs where no database and no salt exist (a pull-request check in
the in-your-language repository, or a maintainer's laptop before an import). It reads the file
with the same reader the importer uses, checks the pin, and runs the
mechanical checks over the ``Suggested`` column. Its one job is a report that
names every failing row by its key, so a reviewer can fix a file without a
maintainer translating a stack trace.
"""

from __future__ import annotations

import json
import random
import re
import time

import pytest

from legesher_i18n.intake.review_gate import (
    Finding,
    GateReport,
    _emails,
    gate_review_file,
)
from legesher_i18n.intake.review_template import known_pack_versions
from legesher_i18n.intake.review_template import parse_metadata_line
from legesher_i18n.schema_validator import (
    _UNICODE_OF_CPYTHON,
    TIERED_IDENTIFIER_RELEASE,
)
from tests.interpreter_gaps import (
    IDENTIFIER_RULES_ARE_UNICODE_15_1,
    NEWER_IDENTIFIER_SAMPLES,
)
from tests.review_fixtures import (
    CODES,
    PACKS_DIR,
    PR_AUTHOR,
    REGISTRY,
    current_word,
    fill,
    outside_code_spans,
    review_path,
    row_cells,
    pinned,
    template_text,
)
from tests.timing import assert_within

SI = template_text("si")
#: The release and the Python file the Sinhala template is pinned to today.
SI_VERSION = pinned("si", "pack_version")
SI_PYTHON = pinned("si", "python")

#: A Sinhala suggestion with U+200D on a row pinned at the newest Python that also
#: ships for 3.10 to 3.12. Only Unicode 15.1 tables (CPython 3.13+) can judge
#: the joiner; older tables make the gate report instead of guess, so the
#: joiner-word tests below assert one branch each.
JOINER_SUGGESTION = {"keywords.is": ("`අනන්\u200dයවේ`", "වේ alone means becomes")}


def python_versions(code: str) -> set[str]:
    (packs,) = (PACKS_DIR / code).glob("legesher_i18n_python_*/packs")
    return {path.stem for path in packs.glob("3.*.yml")}


def gate(text: str, code: str = "si", **overrides):
    arguments = {
        "template_text": template_text(code),
        "path": review_path(code),
        "author": PR_AUTHOR,
        "known_versions": known_pack_versions(PACKS_DIR / code, use_git=False),
        "python_versions": python_versions(code),
        "registry_entry": REGISTRY[code],
    }
    arguments.update(overrides)
    return gate_review_file(text, **arguments)


def failing(report, check: str) -> dict[str, str]:
    return {
        finding.key: finding.detail
        for finding in report.findings
        if finding.check == check and finding.severity == "fail"
    }


@pytest.mark.parametrize("code", CODES)
def test_every_template_endorsed_throughout_passes(code: str) -> None:
    template = template_text(code)
    text = fill(template, {key: ("", "✓") for key in row_cells(template)})
    report = gate(text, code)
    assert report.passed, report.to_markdown()


def test_an_invalid_identifier_fails_by_key() -> None:
    report = gate(fill(SI, {"keywords.if": ("`හොත් නම්`", "two words read better")}))
    assert "keywords.if" in failing(report, "identifier")
    assert not report.passed


def test_an_nfkc_unstable_suggestion_fails_by_key() -> None:
    report = gate(fill(SI, {"keywords.if": ("`ﬁහොත්`", "ligature typed by accident")}))
    assert "keywords.if" in failing(report, "nfkc")


def test_a_suggestion_equal_to_another_rows_current_word_collides() -> None:
    taken = current_word(SI, "keywords.else")
    report = gate(fill(SI, {"keywords.elif": (f"`{taken}`", "shorter")}))
    detail = failing(report, "collision")["keywords.elif"]
    assert "keywords.else" in detail


def test_two_suggestions_that_are_the_same_word_collide() -> None:
    report = gate(
        fill(SI, {"keywords.if": ("`හොත්`", "one"), "keywords.elif": ("`හොත්`", "two")})
    )
    collisions = failing(report, "collision")
    assert {"keywords.if", "keywords.elif"} <= set(collisions)


def test_the_same_word_for_the_keyword_and_the_builtin_type_is_allowed() -> None:
    word = current_word(SI, "builtins.type")
    report = gate(fill(SI, {"keywords.type": (f"`{word}`", "keep the pair")}))
    assert "keywords.type" not in failing(report, "collision")


def test_a_suggestion_that_is_a_live_python_name_collides() -> None:
    report = gate(fill(SI, {"builtins.print": ("`list`", "short")}))
    assert "builtins.print" in failing(report, "collision")


def test_a_suggestion_equal_to_its_own_english_term_is_not_a_collision() -> None:
    report = gate(fill(SI, {"builtins.print": ("`print`", "loanword in daily use")}))
    assert "builtins.print" not in failing(report, "collision")


@pytest.mark.skipif(
    not IDENTIFIER_RULES_ARE_UNICODE_15_1,
    reason="judging U+200D needs Unicode 15.1 tables (CPython 3.13 or newer)",
)
def test_a_joiner_word_on_a_row_that_covers_python_3_10_warns_by_key() -> None:
    report = gate(fill(SI, JOINER_SUGGESTION))
    tier = {f.key: f for f in report.findings if f.check == "version-tier"}
    assert tier["keywords.is"].severity == "warn"
    assert "3.10 to 3.12" in tier["keywords.is"].detail
    assert report.passed


@pytest.mark.skipif(
    IDENTIFIER_RULES_ARE_UNICODE_15_1,
    reason="the older-tables branch: CPython 3.10 to 3.12 cannot judge U+200D",
)
def test_a_joiner_word_on_older_tables_is_reported_not_judged() -> None:
    report = gate(fill(SI, JOINER_SUGGESTION))
    tier = {f.key: f for f in report.findings if f.check == "version-tier"}
    assert tier["keywords.is"].severity == "warn"
    assert "3.10 to 3.12" in tier["keywords.is"].detail
    identifier = failing(report, "identifier")
    assert set(identifier) == {"keywords.is"}
    assert "cannot judge" in identifier["keywords.is"]
    assert "3.13 or newer" in identifier["keywords.is"]
    assert {f.check for f in report.findings if f.severity == "fail"} == {"identifier"}
    assert not report.passed


def test_a_joiner_word_is_an_invalid_identifier_at_a_python_3_12_pin() -> None:
    template = SI.replace(f"python={SI_PYTHON}", "python=3.12", 1)
    text = fill(template, {"keywords.is": ("`අනන්\u200dයවේ`", "")})
    report = gate(text, template_text=template)
    assert "keywords.is" in failing(report, "identifier")


def test_an_unknown_pin_fails_and_names_the_version() -> None:
    text = fill(SI).replace(f"pack_version={SI_VERSION}", "pack_version=9.9.9", 1)
    report = gate(text)
    assert not report.passed
    assert "9.9.9" in report.to_markdown()


def test_a_template_and_review_that_agree_on_an_unknown_pin_still_fail() -> None:
    template = SI.replace(f"pack_version={SI_VERSION}", "pack_version=9.9.9", 1)
    report = gate(fill(template), template_text=template)
    pins = [f.detail for f in report.findings if f.check == "pin"]
    assert pins and "9.9.9" in pins[0]
    assert not report.passed


def test_a_refused_file_is_a_report_not_an_exception() -> None:
    report = gate(fill(SI, ticked=range(4)))
    assert not report.passed
    assert "CONTRIBUTOR_PRIVACY.md" in report.to_markdown()


def test_the_report_names_every_failing_row() -> None:
    text = fill(
        SI,
        {
            "keywords.if": ("`හොත් නම්`", ""),
            "keywords.else": ("`ﬁ`", ""),
            "builtins.print": ("`list`", ""),
        },
    )
    markdown = gate(text).to_markdown()
    for key in ("keywords.if", "keywords.else", "builtins.print"):
        assert f"`{key}`" in markdown


def test_a_clean_report_says_so_and_counts_what_it_read() -> None:
    text = fill(SI, {"keywords.and": ("", "✓"), "keywords.if": ("`හොත්`", "names")})
    report = gate(text)
    assert report.passed
    markdown = report.to_markdown()
    assert "No failing rows" in markdown
    assert "1 suggestion" in markdown and "1 endorsement" in markdown


# --- review findings (fix pass) ------------------------------------------------------


def test_reviewer_text_cannot_break_out_of_the_report() -> None:
    hostile = "a` ![t](https://example.invalid/beacon.png) @legesher/maintainers `b"
    text = fill(
        SI, {"keywords.if": (f"``{hostile}``", "")}, username="@legesher/maintainers"
    )
    markdown = gate(text).to_markdown()
    for line in markdown.splitlines():
        if "beacon" in line or "@legesher" in line:
            # Every occurrence sits inside a code span: strip the spans, nothing remains.
            stripped = re.sub(r"(`+).*?\1", "", line)
            assert "beacon" not in stripped and "@legesher" not in stripped, line


def test_an_interpreter_without_the_3_13_tables_does_not_guess(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import legesher_i18n.intake.review_gate as review_gate

    monkeypatch.setattr(review_gate, "_RUNNING_UNICODE", (15, 0, 0))
    report = gate(fill(SI, {"keywords.is": ("`\u200dනන්\u200dයවේ`", "")}))
    detail = failing(report, "identifier")["keywords.is"]
    assert "cannot judge" in detail


def test_a_suggestion_equal_to_an_earlier_tier_word_collides() -> None:
    cells = row_cells(SI)["builtins.print"]
    earlier = re.search(r"`([^`]+)`", cells[3]).group(1)  # type: ignore[union-attr]
    report = gate(fill(SI, {"builtins.input": (f"`{earlier}`", "")}))
    assert "builtins.print" in failing(report, "collision")["builtins.input"]


def test_an_email_in_the_credit_name_is_flagged() -> None:
    report = gate(fill(SI, credit="this name: `someone@example.com`"))
    assert any(f.check == "privacy" for f in report.findings)


@pytest.mark.parametrize(
    "where",
    ["path", "digest", "pack_version"],
)
def test_metadata_and_path_cannot_break_out_of_the_report(where: str) -> None:
    payload = "x`![b](https://example.invalid/beacon.png)`@legesher/maintainers`y"
    text = fill(SI)
    path = review_path("si")
    if where == "path":
        path = f"reviews/si/si-{payload}.md"
    else:
        field = {"digest": "digest=", "pack_version": "pack_version="}[where]
        start = text.index(field) + len(field)
        end = text.index(" ", start)
        text = text[:start] + payload + text[end:]
    markdown = gate(text, path=path).to_markdown()
    assert "beacon" in markdown
    for line in markdown.splitlines():
        stripped = re.sub(r"(`+).*?\1", "", line)
        assert "beacon" not in stripped and "@legesher" not in stripped, line


def test_parse_notes_appear_in_the_report_without_failing_it() -> None:
    report = gate(fill(SI, {"keywords.async": ("", "Keep")}))
    assert report.passed
    notes = [f for f in report.findings if f.severity == "note"]
    assert any("Keep without a note" in f.detail for f in notes)


# --- one rule per CPython release, judged from the tables ----------------------

TABLE_RELEASES = sorted(NEWER_IDENTIFIER_SAMPLES)


def _unicode_tuple(release: tuple[int, int]) -> tuple[int, ...]:
    return tuple(int(part) for part in _UNICODE_OF_CPYTHON[release].split("."))


@pytest.mark.parametrize(
    "release", TABLE_RELEASES, ids=lambda release: f"{release[0]}.{release[1]}"
)
def test_a_word_is_not_an_identifier_below_the_release_it_needs(
    release: tuple[int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    import legesher_i18n.intake.review_gate as review_gate

    word = "a" + NEWER_IDENTIFIER_SAMPLES[release]
    below = f"{release[0]}.{release[1] - 1}"

    class ReadsEverythingAsAName:
        identifier_valid = True

    # An interpreter that reads the word as a name, whatever tables it has:
    # the answer for a pin below the release comes from the pinned tables
    # alone. It used to be the running interpreter's answer for anything
    # newer than 3.13, and without this stand-in an interpreter older than
    # the release gives the right answer for the wrong reason.
    monkeypatch.setattr(
        review_gate, "validate_surface", lambda *_, **__: ReadsEverythingAsAName()
    )
    for tables in [(15, 0, 0), *(_unicode_tuple(r) + (0,) for r in TABLE_RELEASES)]:
        monkeypatch.setattr(review_gate, "_RUNNING_UNICODE", tables)
        assert review_gate._identifier_at(word, "x", below) is False, tables


@pytest.mark.parametrize(
    "release", TABLE_RELEASES, ids=lambda release: f"{release[0]}.{release[1]}"
)
def test_an_interpreter_with_older_tables_does_not_guess_at_any_release(
    release: tuple[int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    import legesher_i18n.intake.review_gate as review_gate

    word = "a" + NEWER_IDENTIFIER_SAMPLES[release]
    pin = f"{release[0]}.{release[1]}"
    needed = _unicode_tuple(release)
    older = (needed[0], needed[1] - 1) if needed[1] else (needed[0] - 1, 9)
    monkeypatch.setattr(review_gate, "_RUNNING_UNICODE", (*older, 0))
    assert not review_gate._can_judge(release)
    assert review_gate._identifier_at(word, "x", pin) is None
    monkeypatch.setattr(review_gate, "_RUNNING_UNICODE", (*needed, 0))
    assert review_gate._can_judge(release)


@pytest.mark.parametrize(
    "release", TABLE_RELEASES, ids=lambda release: f"{release[0]}.{release[1]}"
)
def test_a_word_is_an_identifier_at_its_release_where_the_tables_know_it(
    release: tuple[int, int],
) -> None:
    import legesher_i18n.intake.review_gate as review_gate

    word = "a" + NEWER_IDENTIFIER_SAMPLES[release]
    pin = f"{release[0]}.{release[1]}"
    expected = True if review_gate._can_judge(release) else None
    assert review_gate._identifier_at(word, "x", pin) is expected


def test_a_suggestion_newer_than_the_pinned_python_names_the_release_it_needs() -> None:
    template = template_text("ar")
    pin = tuple(int(part) for part in parse_metadata_line(template).python.split("."))
    newer = [release for release in TABLE_RELEASES if release > pin]
    if not newer:
        pytest.skip(f"no table is newer than the pinned Python {pin}")
    release = newer[0]
    sample = NEWER_IDENTIFIER_SAMPLES[release]
    report = gate(fill(template, {"keywords.is": (f"`هو{sample}`", "")}), "ar")
    detail = failing(report, "identifier")["keywords.is"]
    assert f"on Python {pin[0]}.{pin[1]}" in detail
    assert f"U+{ord(sample):04X}" in detail
    assert f"(CPython {release[0]}.{release[1]}+)" in detail
    assert "cannot judge" not in detail
    assert not report.passed


def _tier_findings(report) -> dict:
    return {f.key: f for f in report.findings if f.check == "version-tier"}


def _pinned(template: str) -> tuple[int, ...]:
    return tuple(int(part) for part in parse_metadata_line(template).python.split("."))


def _releases_the_pin_reads(template: str) -> list[tuple[int, int]]:
    usable = [release for release in TABLE_RELEASES if release <= _pinned(template)]
    assert usable, "the pinned Python predates every table"
    return usable


@pytest.mark.parametrize(
    "release", TABLE_RELEASES, ids=lambda release: f"{release[0]}.{release[1]}"
)
def test_the_tier_warning_names_the_release_and_the_versions_that_cannot_read_it(
    release: tuple[int, int],
) -> None:
    # A row that ships from 3.10 with a word that needs a newer release: the
    # warning says which versions need a second spelling, up to the release
    # before the one the word needs. It only knew the 3.13 boundary.
    template = template_text("ar")
    if release not in _releases_the_pin_reads(template):
        pytest.skip(f"the template pins Python older than {release}")
    sample = NEWER_IDENTIFIER_SAMPLES[release]
    report = gate(fill(template, {"keywords.is": (f"`هو{sample}`", "")}), "ar")
    finding = _tier_findings(report)["keywords.is"]
    assert finding.severity == "warn"
    assert f"U+{ord(sample):04X}" in finding.detail
    assert f"(CPython {release[0]}.{release[1]}+)" in finding.detail
    assert f"3.10 to {release[0]}.{release[1] - 1}" in finding.detail
    assert "an identifier character only from the Python release named" in (
        finding.detail
    )
    # The exporter writes a second spelling across one boundary. Past it the
    # warning says the word will be refused; at it, that would be untrue.
    refused = "it refuses this word as written" in finding.detail
    assert refused is (release > TIERED_IDENTIFIER_RELEASE)


def test_the_tier_warning_reads_the_row_s_own_first_version() -> None:
    # A row that starts at 3.13 with a word carrying a 3.13 character and a
    # 3.14 one. The 3.13 character is readable everywhere the row ships, so
    # only the newer one is named, and the one version that cannot read the
    # word is 3.13 itself. A rule written as "the row starts before 3.13"
    # says nothing here, and one that names every newer character names both.
    template = template_text("ar")
    if (3, 14) not in _releases_the_pin_reads(template):
        pytest.skip("the template pins Python older than 3.14")
    old, new = NEWER_IDENTIFIER_SAMPLES[(3, 13)], NEWER_IDENTIFIER_SAMPLES[(3, 14)]
    key = "exceptions.pythonfinalizationerror"
    report = gate(fill(template, {key: (f"`خطا{old}ء{new}`", "")}), "ar")
    detail = _tier_findings(report)[key].detail
    assert f"U+{ord(new):04X}" in detail
    assert f"U+{ord(old):04X}" not in detail
    assert "this row also ships for Python 3.13," in detail
    assert "3.10" not in detail


def test_the_tier_warning_counts_the_characters_it_names() -> None:
    template = template_text("ar")
    if (3, 14) not in _releases_the_pin_reads(template):
        pytest.skip("the template pins Python older than 3.14")
    old, new = NEWER_IDENTIFIER_SAMPLES[(3, 13)], NEWER_IDENTIFIER_SAMPLES[(3, 14)]
    report = gate(fill(template, {"keywords.is": (f"`هو{old}ء{new}`", "")}), "ar")
    detail = _tier_findings(report)["keywords.is"].detail
    assert f"U+{ord(old):04X}" in detail and f"U+{ord(new):04X}" in detail
    assert "identifier characters only from the Python releases named" in detail

    # Two characters one release added: several characters, one release.
    report = gate(fill(template, {"keywords.is": (f"`هو{old}ء\u200c`", "")}), "ar")
    detail = _tier_findings(report)["keywords.is"].detail
    assert "U+200C" in detail and "U+200D" in detail
    assert "identifier characters only from the Python release named" in detail


# --- a pin that is not a version ----------------------------------------------


@pytest.mark.parametrize(
    "pin",
    [
        "3.x",
        "x",
        "3",
        # Longer than ``int`` will parse (its limit is 4,300 digits), and still
        # a first line the check reads (``MAX_LINE``).
        pytest.param("3." + "9" * 4400, id="4400-digits"),
    ],
)
@pytest.mark.parametrize(
    "word",
    [
        pytest.param("هو هي", id="two-words"),
        *(
            pytest.param(f"هو{sample}", id=f"{release[0]}.{release[1]}-character")
            for release, sample in sorted(NEWER_IDENTIFIER_SAMPLES.items())
        ),
    ],
)
def test_a_pin_that_is_not_a_version_is_a_report_not_an_exception(
    pin: str, word: str
) -> None:
    # The file is untrusted. The pin was parsed as a version for every word
    # that failed the identifier check, so a malformed pin with any invalid
    # suggestion raised instead of reporting.
    base = template_text("ar")
    current = parse_metadata_line(base).python
    template = base.replace(f"python={current}", f"python={pin}", 1)
    assert template != base
    report = gate(
        fill(template, {"keywords.is": (f"`{word}`", "")}), "ar", template_text=template
    )
    assert not report.passed
    assert [f for f in report.findings if f.check == "pin" and f.severity == "fail"]
    if " " in word:
        assert "keywords.is" in failing(report, "identifier")


def test_a_pin_that_is_not_a_version_does_not_stop_a_sound_file() -> None:
    # The pin is read for every suggestion, valid ones included.
    base = template_text("ar")
    current = parse_metadata_line(base).python
    template = base.replace(f"python={current}", "python=3." + "9" * 4400, 1)
    report = gate(
        fill(template, {"keywords.is": ("`هو`", "")}), "ar", template_text=template
    )
    assert {f.check for f in report.findings if f.severity == "fail"} == {"pin"}


# --- email addresses, read from the @ outwards (CORE-3137) ------------------------

#: The pattern the check read with before. :func:`_emails` goes over the text
#: once and must find the same addresses.
ONE_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

EMAIL_TEXTS = [
    "write to reviewer@example.org please",
    "reviewer@example.org",
    "<first.last+tag@mail.example.co.uk>",
    "a@b.co,c@d.org",
    # Two addresses with nothing between them that ends the first.
    "one@example.org%two@example.org",
    "one@example.org_two@example.org",
    "x@y.orgz@w.io",
    "a@b.co1",
    "a.@b-.co",
    "name@sub-domain.example.museum",
    "1@2.ab",
    "a@@b.co",
    "a@b@c.co",
    "@example.org",
    "reviewer@",
    "reviewer@example",
    "reviewer@example.o",
    "reviewer@.org",
    # A letter outside ASCII ends what stands before the @.
    "réviewer@example.org",
    "അവൻ@example.org",
    "നന്ദി reviewer@example.org നന്ദി",
    "راسلني: reviewer@example.org",
    "ติดต่อ reviewer@example.org",
    "",
    "no address here",
]


@pytest.mark.parametrize("text", EMAIL_TEXTS)
def test_the_addresses_found_are_the_ones_the_one_pattern_finds(text: str) -> None:
    assert _emails(text) == ONE_PATTERN.findall(text)


def test_the_address_cases_hold_addresses_and_near_misses() -> None:
    found = [len(ONE_PATTERN.findall(text)) for text in EMAIL_TEXTS]
    assert found.count(0) >= 8 and found.count(1) >= 8 and found.count(2) >= 3


def test_generated_text_gives_the_addresses_the_one_pattern_finds() -> None:
    parts = ["a", ".", "@", "-", "+", "%", "_", "b.co", " ", ",", "<", ">", "é", "1"]
    parts += ["x@y.org", "A", "..", "හ", "@b.co"]
    rng = random.Random(3137)
    with_an_address = 0
    for _ in range(6000):
        text = "".join(rng.choice(parts) for _ in range(rng.randint(0, 16)))
        expected = ONE_PATTERN.findall(text)
        assert _emails(text) == expected, text
        with_an_address += bool(expected)
    assert with_an_address > 1500


EMAIL_SHAPES = {
    "letters": "a" * 400_000,
    "dots": "a." * 200_000,
    "at-signs": "a@" * 200_000,
    "at-dot": "a@a." * 100_000,
    "a-long-name-before-each-at": ("a" * 999 + "@") * 400,
    "a-long-domain": "a@" + "b" * 400_000,
    "addresses": "reviewer@example.org " * 20_000,
}


@pytest.mark.parametrize("text", EMAIL_SHAPES.values(), ids=EMAIL_SHAPES)
@pytest.mark.timing
def test_long_text_is_searched_for_addresses_in_one_pass(text: str) -> None:
    """The time grows with the length of the text and no faster."""
    start = time.perf_counter()
    found = _emails(text)
    elapsed = (time.perf_counter() - start) * 1000
    assert len(found) == (20_000 if text.startswith("reviewer") else 0)
    assert_within(elapsed, 500, "400,000 characters searched for addresses")


def test_an_address_in_comments_notes_or_between_long_words_is_a_warning() -> None:
    word = "a" * 2000
    text = fill(
        SI,
        {"keywords.and": ("", f"✓ {word} reviewer@example.org {word}")},
        notes=f"{word}\nwrite to second@example.org\n{word}",
    )
    report = gate(text)
    warned = [f.detail for f in report.findings if f.check == "privacy"]
    assert len(warned) == 2
    assert "`reviewer@example.org`" in warned[0] and "`second@example.org`" in warned[1]


# --- what the report prints (CORE-3137) -------------------------------------------

#: An escape, the one-byte CSI, a bell, and direction characters of each kind:
#: an override, an isolate and a mark.
ACTING = ["\x1b", "\x9b", "\x07", "\u202e", "\u2066", "\u200f"]


@pytest.mark.parametrize("char", ACTING, ids=lambda char: f"U+{ord(char):04X}")
def test_the_report_prints_no_control_or_direction_character(char: str) -> None:
    name = f"U+{ord(char):04X}"
    first, rest = SI.split("\n", 1)
    digest = parse_metadata_line(SI).digest
    text = fill(
        first.replace(f"digest={digest}", f"digest={digest}{char}") + "\n" + rest,
        {"keywords.is": (f"`වේ{char}`", "")},
    )
    report = gate(text, path=review_path("si").replace(".md", f"{char}.md"))
    assert not report.passed
    markdown, data = report.to_markdown(), json.loads(report.to_json())
    assert char not in markdown and char not in report.to_json()
    # The path, the pin from the file's own first line, and the word.
    assert name in data["path"] and name in data["pin"]
    on_the_row = [f["detail"] for f in data["findings"] if f["key"] == "keywords.is"]
    assert on_the_row and all(f"`වේ{name}`" in detail for detail in on_the_row)
    assert markdown.count(name) >= 4
    assert f"Pin: `{data['pin']}`" in markdown


@pytest.mark.parametrize("char", ACTING, ids=lambda char: f"U+{ord(char):04X}")
def test_the_report_itself_prints_no_control_or_direction_character(char: str) -> None:
    """Whatever a finding holds: the report does not count on each message to be inert."""
    name = f"U+{ord(char):04X}"
    report = GateReport(
        path="reviews/si/si.md",
        pin=None,
        findings=[
            Finding(None, "structure", "fail", f"a detail that holds {char} as it came")
        ],
    )
    markdown, data = report.to_markdown(), report.to_dict()
    assert char not in markdown and f"holds {name} as it came" in markdown
    assert data["findings"][0]["detail"] == f"a detail that holds {name} as it came"


@pytest.mark.parametrize(
    "value", ["![x](https://example.org/x.png)", "@legesher/maintainers"]
)
def test_the_python_pin_of_a_file_is_printed_inside_a_code_span(value: str) -> None:
    current = parse_metadata_line(SI).python
    text = fill(
        SI.replace(f"python={current}", f"python={value}", 1),
        {"keywords.is": ("`හො ත්`", "")},
    )
    report = gate(text)
    assert f"on Python `{value}`" in failing(report, "identifier")["keywords.is"]
    assert value in report.to_markdown()
    assert value not in outside_code_spans(report.to_markdown())
