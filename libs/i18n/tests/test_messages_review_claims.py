"""What a messages template tells a reviewer about the check is true (CORE-3232).

A messages template says, in sentences, what the review check does: which
answers fail, what each sign needs, what may be deleted. Each of those
sentences is tied here to the check's behaviour on a file a reviewer could
send. A sentence that is reworded or removed fails by the claim's name, a
check that stops doing what the sentence says fails by the same name, and a
new sentence about the check that no claim covers fails until one is written.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

import pytest

from legesher_i18n.intake import messages_gate as mg
from legesher_i18n.intake import messages_template as mt
from legesher_i18n.intake.review_parser import RESPONSES, UNANSWERED
from legesher_i18n.pack_messages import (
    FORBIDDEN_BIDI,
    PLACEHOLDER,
    message_fingerprint,
    messages_structure_errors,
    used_placeholders,
)
from tests.messages_review_fixtures import (
    AUTHOR,
    BLUE,
    GREEN,
    PURPLE,
    RED,
    RTL,
    WITH_MESSAGES,
    YELLOW,
    another,
    check,
    clean,
    fill,
    filler,
    own_cell,
    path_for,
    rows,
    template,
    with_names,
)
from tests.review_fixtures import PACKS_DIR, REGISTRY

SIGNS = (GREEN, YELLOW, BLUE, RED, PURPLE)


def committed(code: str) -> str:
    return (PACKS_DIR / code / "MESSAGES.md").read_text(encoding="utf-8")


def meta(code: str) -> mt.MessagesTemplateMetadata:
    return mt.parse_metadata_line(committed(code))


def one(code: str, position: int, answer: tuple) -> mg.MessagesGateReport:
    """The report on a file where one message carries *answer* and the rest are endorsed."""
    return check(code, fill(template(code)[0], {position: answer}))


def passes(report: mg.MessagesGateReport) -> None:
    assert report.passed and not report.findings, report.to_markdown()


def fails(report: mg.MessagesGateReport, check_name: str) -> None:
    assert not report.passed, report.to_markdown()
    got = {(finding.check, finding.severity) for finding in report.findings}
    assert got == {(check_name, "fail")}, report.to_markdown()


def word(code: str) -> str:
    """One word in the language's own writing."""
    return re.search(r"[^\W\d_]+", filler(code)).group()


def edit(code: str, position: int, change: Callable[[list[str]], None]) -> str:
    """The fully endorsed file with one message row's cells changed in place."""
    out, seen = [], -1
    for line in clean(code).split("\n"):
        cells = mg._raw_cells(line) if line.startswith("| `") else []
        if len(cells) == 7 and mg._KEY_CELL_RE.fullmatch(cells[0]):
            seen += 1
            if seen == position:
                change(cells)
                line = "| " + " | ".join(cells) + " |"
        out.append(line)
    return "\n".join(out)


# ---------------------------------------------------------------------------
# The claims, each beside the behaviour that makes it true
# ---------------------------------------------------------------------------


def _copy_path(code: str) -> None:
    told = sentence("copy path", code).split("`")[1]
    assert told.replace("<your-github-username>", AUTHOR) == path_for(code)
    passes(
        check(code, clean(code), path=told.replace("<your-github-username>", AUTHOR))
    )
    fails(check(code, clean(code), path=told), "submitter")
    fails(check(code, clean(code), path=told.replace("-messages", "")), "submitter")


def _answer_every(code: str) -> None:
    passes(check(code, clean(code)))
    for position in range(len(rows(code))):
        fails(one(code, position, (UNANSWERED, None, "")), "response")
    kept = [line for line in clean(code).split("\n") if rows(code)[-1].key not in line]
    fails(check(code, "\n".join(kept)), "structure")


def _names(code: str) -> None:
    position = with_names(code)
    name = PLACEHOLDER.search(rows(code)[position].text).group(1)
    held = "{" + name + "}"
    good = another(code, position)
    passes(one(code, position, (BLUE, own_cell(code, good), "")))
    for bad in (
        good.replace(held, ""),
        f"{good} {{{word(code)}}}",
        good.replace(held, "{" + word(code) + "}"),
        good.replace(held, name),
        good.replace(held, held.upper()),
    ):
        assert bad != good
        fails(one(code, position, (BLUE, own_cell(code, bad), "")), "names-in-braces")


def _any_order(code: str) -> None:
    position = next(
        index
        for index, row in enumerate(rows(code))
        if len(used_placeholders(row.english)) > 1
    )
    names = sorted(used_placeholders(rows(code)[position].english))
    for order in (names, names[::-1]):
        moved = " ".join(f"{word(code)} {{{name}}}" for name in order)
        passes(one(code, position, (BLUE, own_cell(code, moved), "")))


def _sign_only(code: str) -> None:
    position = with_names(code)
    for sign in SIGNS:
        needs = own_cell(code, another(code, position))
        passes(one(code, position, (sign, needs, filler(code))))
        fails(
            one(code, position, (f"{sign} {word(code)}", needs, filler(code))),
            "response",
        )
        fails(
            one(code, position, (f"{word(code)} {sign}", needs, filler(code))),
            "response",
        )
    fails(one(code, position, (GREEN + RED, None, "")), "response")


def _open_on_every(code: str) -> None:
    for position in range(len(rows(code))):
        report = one(
            code, position, (GREEN, own_cell(code, another(code, position)), "")
        )
        passes(report)
        assert report.counts["sentence"] == 1
        assert report.counts["endorsement"] == len(rows(code))


def _hashtags(code: str) -> None:
    position = with_names(code)
    for tag, sign in RESPONSES.items():
        own = own_cell(code, another(code, position))
        for free in ("#formal", "#informal", "#region"):
            passes(one(code, position, (sign, own, f"{free} {filler(code)}")))
        harmful = one(code, position, (sign, own, f"#harmful {filler(code)}"))
        if tag == "flag":
            passes(harmful)
        else:
            fails(harmful, "also-fill-in")


def _leave_as_they_are(code: str) -> None:
    position = with_names(code)
    first, rest = clean(code).split("\n", 1)
    for changed in (
        first.replace(meta(code).digest, "0" * 12),
        first.replace("-->", " -->"),
        first.replace(f"python={meta(code).python}", "python=3.10"),
    ):
        assert changed != first
        fails(check(code, changed + "\n" + rest), "structure")

    def key(cells: list[str]) -> None:
        cells[0] = "`NameError.made_up_here`"

    def english(cells: list[str]) -> None:
        cells[1] += "!"

    def pack_sentence(cells: list[str]) -> None:
        cells[2] = cells[2].replace(word(code), word(code) * 2, 1) + "!"

    for change in (key, english, pack_sentence):
        assert edit(code, position, change) != clean(code)
        fails(check(code, edit(code, position, change)), "structure")


def _empty_pair(code: str) -> None:
    for _, cells in mg._message_rows(committed(code).split("\n")):
        assert cells[5] == mt.RTL_EMPTY
    position = with_names(code)
    between = mt.RTL_EMPTY.replace("><", f"> {another(code, position)} <")
    if between == mt.RTL_EMPTY:
        between = f"{mt.RTL_OPEN} {another(code, position)} {mt.RTL_CLOSE}"
    report = one(code, position, (BLUE, between, ""))
    passes(report)
    assert report.counts["sentence"] == 1


def _pair_deleted(code: str) -> None:
    position = with_names(code)
    sentence_ = another(code, position)
    kept = one(code, position, (BLUE, own_cell(code, sentence_), ""))
    deleted = one(code, position, (BLUE, own_cell(code, sentence_, wrap=False), ""))
    passes(deleted)
    assert deleted.to_dict() == kept.to_dict()
    # Deleted on every message, with nothing typed: still a file that passes.
    bare = fill(template(code)[0], default=(GREEN, "", ""))
    assert [cells[5] for _, cells in mg._message_rows(bare.split("\n"))] == [""] * len(
        rows(code)
    )
    passes(check(code, bare))


def _hidden_direction(code: str) -> None:
    position = with_names(code)
    row = rows(code)[position]
    for point in sorted(FORBIDDEN_BIDI):
        hidden = another(code, position) + chr(point)
        fails(one(code, position, (BLUE, own_cell(code, hidden), "")), "direction")
        fails(
            one(code, position, (YELLOW, None, filler(code) + chr(point))), "direction"
        )
        refused = messages_structure_errors(
            {
                "cpython": {
                    row.key: {"text": hidden, "src": message_fingerprint(row.english)}
                }
            }
        )
        assert refused and f"U+{point:04X}" in refused[0], (
            "and so does the language pack"
        )


def _python_marks(code: str) -> None:
    position = with_names(code)
    name = PLACEHOLDER.search(rows(code)[position].text).group(1)
    base = another(code, position)
    for kept in (
        base.replace("{" + name + "}", "'{" + name + "}',"),
        f"{base} '=='",
        f"{base} ':'",
        f"{base} ','",
        f"{base} ';'",
        f"{base} '?'",
        f"{base} print(...)",
    ):
        report = one(code, position, (BLUE, own_cell(code, kept), ""))
        assert "punctuation" not in {f.check for f in report.findings}, (
            report.to_markdown()
        )
        assert report.passed


@dataclass(frozen=True)
class Claim:
    text: Callable[[str], str]
    holds: Callable[[str], None]
    rtl_only: bool = False


def _folder(code: str) -> str:
    return str(REGISTRY[code]["bcp47"])


CLAIMS: dict[str, Claim] = {
    "copy path": Claim(
        lambda code: (
            f"Copy this file to `reviews/{_folder(code)}/{_folder(code)}-messages-"
            f"v{meta(code).pack_version}-<your-github-username>.md`"
        ),
        _copy_path,
    ),
    "answer every message": Claim(
        lambda code: f"Answer every message ({len(rows(code))} messages).",
        _answer_every,
    ),
    "every message needs a sign": Claim(
        lambda code: (
            "Every message needs one, and the review check fails while any message "
            f"still shows {UNANSWERED}."
        ),
        _answer_every,
    ),
    "names kept": Claim(
        lambda code: (
            "Keep each name exactly as written, braces included. Do not translate it."
        ),
        _names,
    ),
    "names missing, added or renamed": Claim(
        lambda code: "The review check fails when a name is missing, added or renamed.",
        _names,
    ),
    "names in any order": Claim(
        lambda code: (
            "Put it wherever it reads naturally in your sentence. The order may differ "
            "from the English."
        ),
        _any_order,
    ),
    "the sign only": Claim(lambda code: "Type the sign only.", _sign_only),
    "open on every message": Claim(
        lambda code: (
            f"`{mt.OWN_COLUMN}` is open on every message, so you can endorse the current "
            "sentence and still offer another one there."
        ),
        _open_on_every,
    ),
    "hashtags": Claim(
        lambda code: (
            "`#formal` or `#informal` for its register, `#region` when it belongs to one "
            f"region or dialect, `#harmful` (with {RED} only)"
        ),
        _hashtags,
    ),
    "leave as they are": Claim(
        lambda code: (
            "Leave the first line of the file, the key, the English sentence and the "
            "sentence in the pack as they are."
        ),
        _leave_as_they_are,
    ),
    "marks that are code": Claim(
        lambda code: "Marks that are Python itself stay as they are", _python_marks
    ),
    "quotes around a name": Claim(
        lambda code: (
            "Quote marks directly around a name in braces, as in `'{name}'`, stay as they are."
        ),
        _python_marks,
    ),
    "the empty pair": Claim(
        lambda code: (
            f"The `{mt.OWN_COLUMN}` cell already holds an empty pair. Type your sentence "
            "between the two parts."
        ),
        _empty_pair,
        rtl_only=True,
    ),
    "the pair deleted": Claim(
        lambda code: (
            "If you delete the pair, your answer still counts. Only the way the cell is "
            "shown changes."
        ),
        _pair_deleted,
        rtl_only=True,
    ),
    "hidden direction characters": Claim(
        lambda code: (
            "Do not add hidden direction characters to fix how a line looks. The review "
            "check refuses them, and so does the language pack."
        ),
        _hidden_direction,
        rtl_only=True,
    ),
}


def sentence(name: str, code: str) -> str:
    return CLAIMS[name].text(code)


def _cases() -> list[tuple[str, str]]:
    return [
        (name, code)
        for name, claim in CLAIMS.items()
        for code in (RTL if claim.rtl_only else WITH_MESSAGES)
    ]


@pytest.mark.parametrize(("name", "code"), _cases())
def test_the_template_says_it_and_the_check_does_it(name, code):
    assert sentence(name, code) in committed(code), (
        f"the {code} template no longer says: {sentence(name, code)}"
    )
    CLAIMS[name].holds(code)


@pytest.mark.parametrize("code", [code for code in WITH_MESSAGES if code not in RTL])
def test_a_left_to_right_template_makes_no_right_to_left_claim(code):
    for name, claim in CLAIMS.items():
        if claim.rtl_only:
            assert claim.text(code) not in committed(code), name
    assert mt.RTL_OPEN not in committed(code)


# ---------------------------------------------------------------------------
# The legend's "Also fill in" column
# ---------------------------------------------------------------------------


def _with(sign: str, *, own: bool = False, comment: bool = False):
    def report(code: str) -> mg.MessagesGateReport:
        position = with_names(code)
        cell = own_cell(code, another(code, position)) if own else None
        return one(code, position, (sign, cell, filler(code) if comment else ""))

    return report


#: Name of the tag -> the legend's cell, the answers that pass and the answers that fail.
LEGEND = {
    "endorse": (
        "`Comments`: optional",
        [_with(GREEN), _with(GREEN, comment=True), _with(GREEN, own=True)],
        [],
    ),
    "endorse + note": (
        "`Comments`: the limit",
        [_with(YELLOW, comment=True), _with(YELLOW, comment=True, own=True)],
        [_with(YELLOW), _with(YELLOW, own=True)],
    ),
    "prefer another": (
        f"`{mt.OWN_COLUMN}`: that sentence",
        [_with(BLUE, own=True), _with(BLUE, own=True, comment=True)],
        [_with(BLUE), _with(BLUE, comment=True)],
    ),
    "flag": (
        "`Comments`: why",
        [_with(RED, comment=True), _with(RED, comment=True, own=True)],
        [_with(RED), _with(RED, own=True)],
    ),
    "unsure": (
        "`Comments`: why",
        [_with(PURPLE, comment=True), _with(PURPLE, comment=True, own=True)],
        [_with(PURPLE), _with(PURPLE, own=True)],
    ),
    "not answered": (
        "Replace it with one sign",
        [_with(sign, own=True, comment=True) for sign in SIGNS],
        [_with(UNANSWERED), _with(UNANSWERED, own=True, comment=True), _with("")],
    ),
}


def legend(code: str) -> dict[str, tuple[str, str]]:
    """The legend table of the committed template: name -> (sign, Also fill in)."""
    lines = committed(code).split("\n")
    start = next(i for i, line in enumerate(lines) if line.startswith("| Tag | Name |"))
    assert mg._raw_cells(lines[start])[3] == "Also fill in"
    table = {}
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        sign, name, _, also = mg._raw_cells(line)
        table[name] = (sign, also)
    return table


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_the_legend_lists_the_signs_the_check_reads(code):
    signs = {name: sign for name, (sign, _) in legend(code).items()}
    assert signs == RESPONSES | {"not answered": UNANSWERED}
    assert set(LEGEND) == set(signs)


@pytest.mark.parametrize("code", WITH_MESSAGES)
@pytest.mark.parametrize("name", list(LEGEND))
def test_the_also_fill_in_column_is_what_the_check_asks_for(code, name):
    told, passing, failing = LEGEND[name]
    assert legend(code)[name][1] == told, f"the {code} legend changed for {name}"
    for answer in passing:
        passes(answer(code))
    for answer in failing:
        report = answer(code)
        assert not report.passed, report.to_markdown()
        assert {f.check for f in report.findings} <= {"response", "also-fill-in"}


# ---------------------------------------------------------------------------
# No sentence about the check is left untied
# ---------------------------------------------------------------------------

#: What marks a sentence as saying what the check does.
ABOUT_THE_CHECK = re.compile(
    r"\bcheck\b|\bfails?\b|\brefuses?\b|still counts", re.IGNORECASE
)


def guide_sentences(code: str) -> list[str]:
    """Every sentence of the template outside its tables."""
    sentences = []
    for line in committed(code).split("\n")[1:]:
        if line.startswith(("|", "#")) or not line.strip():
            continue
        line = re.sub(r"^- (\[ \] )?", "", line)
        sentences += re.split(r"(?<=[.?!])\s+(?=[A-Z`])", line)
    return sentences


def test_the_marker_finds_the_sentences_it_is_meant_to():
    found = {
        s
        for code in WITH_MESSAGES
        for s in guide_sentences(code)
        if ABOUT_THE_CHECK.search(s)
    }
    assert len(found) >= 4, found
    assert any("review check fails" in s for s in found)
    assert any("review check refuses" in s for s in found)


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_every_sentence_about_the_check_is_tied_to_a_claim(code):
    tied = [claim.text(code) for claim in CLAIMS.values()]
    untied = [
        told
        for told in guide_sentences(code)
        if ABOUT_THE_CHECK.search(told)
        and not any(told in text or text in told for text in tied)
    ]
    assert not untied, (
        f"the {code} template says something about the check that no claim in this "
        f"module proves: {untied}"
    )


# ---------------------------------------------------------------------------
# The Punctuation table and the punctuation warning read the same marks
# ---------------------------------------------------------------------------


def punctuation_table(code: str) -> dict[str, tuple[str, tuple[str, ...]]]:
    """The committed Punctuation table: role -> (English mark, the pack's marks)."""
    lines = committed(code).split("\n")
    start = next(
        i
        for i, line in enumerate(lines)
        if line.startswith("| Mark | In the English |")
    )
    table = {}
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        role, english, local = mg._raw_cells(line)
        table[role] = (english.strip("`"), tuple(re.findall(r"`([^`]+)`", local)))
    return table


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_the_punctuation_warning_reads_the_templates_punctuation_table(code):
    table = punctuation_table(code)
    assert set(mg.WARNED_MARK_ROLES) <= set(table)
    used = {mark for _, local in table.values() for mark in local}
    position = with_names(code)
    for role, (mark, local) in table.items():
        written = f"{another(code, position)} {word(code)}{mark} {word(code)}"
        report = one(code, position, (BLUE, own_cell(code, written), ""))
        assert report.passed, report.to_markdown()
        warned = [f for f in report.findings if f.check == "punctuation"]
        if role in mg.WARNED_MARK_ROLES and local and mark not in used:
            (finding,) = warned
            assert finding.severity == "warn"
            for shown in local:
                assert mg.code_span(shown) in finding.detail
            assert mg.code_span(mark) in finding.detail
        else:
            assert not warned, report.to_markdown()


def test_some_template_shows_marks_of_its_own():
    own = [
        code
        for code in WITH_MESSAGES
        if any(
            local and mark not in local
            for mark, local in punctuation_table(code).values()
        )
    ]
    assert len(own) > 4, own
