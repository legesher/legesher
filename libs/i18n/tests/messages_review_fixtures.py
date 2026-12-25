"""A messages review file built the way a reviewer fills one in (CORE-3232).

Shared by the tests of the messages review check. Every helper starts from a
pack's own messages template, rendered from the pack's files the way the check
renders it. The languages come from the registry and the pack tree and the
signs from the words review's table; only the sample sentences are typed, in
scripts that carry combining marks or joiners.
"""

from __future__ import annotations

from functools import cache

from legesher_i18n.intake import messages_gate as mg
from legesher_i18n.intake import messages_template as mt
from legesher_i18n.intake.review_parser import RESPONSES
from legesher_i18n.intake.review_template import messages_review_file_name
from legesher_i18n.pack_messages import PLACEHOLDER
from legesher_i18n.surface_validation import allowed_scripts_for
from tests.review_fixtures import CODES, PACKS_DIR, REGISTRY

AUTHOR = "native-reviewer"
GREEN = RESPONSES["endorse"]
YELLOW = RESPONSES["endorse + note"]
BLUE = RESPONSES["prefer another"]
RED = RESPONSES["flag"]
PURPLE = RESPONSES["unsure"]

#: Every pack that has a messages template on disk, and the groups the rules
#: divide them into. All of it is read from the registry and the pack tree.
WITH_MESSAGES = [code for code in CODES if (PACKS_DIR / code / "MESSAGES.md").is_file()]
RTL = [code for code in WITH_MESSAGES if REGISTRY[code]["rtl"]]
LTR = [code for code in WITH_MESSAGES if not REGISTRY[code]["rtl"]]
NON_LATIN = [
    code
    for code in WITH_MESSAGES
    if "Latin" not in (allowed_scripts_for(code) or {"Latin"})
]
LATIN = [code for code in WITH_MESSAGES if code not in NON_LATIN]
#: One pack per script, so a rule is tried in every writing system once.
ONE_PER_SCRIPT = sorted(
    {
        tuple(sorted(allowed_scripts_for(code) or ())): code
        for code in reversed(WITH_MESSAGES)
    }.values()
)

#: Sentences in scripts that carry combining marks or joiners: a Devanagari
#: matra and virama, a Sinhala conjunct with ZWJ, pointed Hebrew, vocalised
#: Arabic, Thai vowel signs and tone marks, and CJK.
SAMPLES = {
    "Devanagari": "\u0928\u093e\u092e \u092a\u0930\u093f\u092d\u093e\u0937\u093f\u0924 \u0928\u0939\u0940\u0902 \u0939\u0948",
    "Sinhala": "\u0dc1\u0dca\u200d\u0dbb\u0dd3 \u0db1\u0db8 \u0d85\u0dbb\u0dca\u0dae \u0daf\u0d9a\u0dca\u0dc0\u0dcf \u0db1\u0dd0\u0dad",
    "Hebrew": "\u05d4\u05b7\u05e9\u05bc\u05c1\u05b5\u05dd \u05dc\u05b9\u05d0 \u05de\u05bb\u05d2\u05b0\u05d3\u05bc\u05b8\u05e8",
    "Arabic": "\u0627\u0644\u0627\u0633\u0645\u064f \u063a\u064a\u0631\u064f \u0645\u064f\u0639\u0631\u0651\u064e\u0641\u064d",
    "Thai": "\u0e44\u0e21\u0e48\u0e44\u0e14\u0e49\u0e01\u0e33\u0e2b\u0e19\u0e14\u0e0a\u0e37\u0e48\u0e2d",
    "Han": "\u540d\u79f0\u672a\u5b9a\u4e49",
}
WITH_SAMPLE = [
    (code, script)
    for code in WITH_MESSAGES
    for script in sorted((allowed_scripts_for(code) or set()) & set(SAMPLES))
]


# ---------------------------------------------------------------------------
# Building a review file the way a reviewer does
# ---------------------------------------------------------------------------


@cache
def template(code: str) -> tuple[str, frozenset[str], frozenset[str]]:
    text, versions, pythons = mg.pack_messages_template(code, packs_root=PACKS_DIR)
    return text, frozenset(versions), frozenset(pythons)


@cache
def rows(code: str) -> tuple[mg._TemplateRow, ...]:
    return tuple(mg._template_rows(template(code)[0].split("\n")))


def path_for(code: str, author: str = AUTHOR) -> str:
    meta = mt.parse_metadata_line(template(code)[0])
    return f"reviews/{meta.bcp47}/" + messages_review_file_name(
        meta.bcp47, author, meta.pack_version
    )


def own_cell(code: str, sentence: str, *, wrap: bool = True) -> str:
    """A ``Your translation`` cell as a reviewer types it: inside the pair when there is one."""
    text = sentence.replace("|", "\\|")
    return (
        f"{mt.RTL_OPEN} {text} {mt.RTL_CLOSE}"
        if REGISTRY[code]["rtl"] and wrap
        else text
    )


def fill(text: str, answers: dict | None = None, default=(GREEN, None, "")) -> str:
    """Answer the message rows: ``answers`` by row position, *default* for the rest.

    An answer is ``(Response cell, Your translation cell or None to leave it,
    Comments cell)``.
    """
    out, position = [], -1
    for line in text.split("\n"):
        cells = mg._raw_cells(line) if line.startswith("| `") else []
        if len(cells) == 7 and mg._KEY_CELL_RE.fullmatch(cells[0]):
            position += 1
            sign, own, comments = (answers or {}).get(position, default)
            cells[4] = sign
            cells[5] = cells[5] if own is None else own
            cells[6] = comments
            line = "| " + " | ".join(cells) + " |"
        out.append(line)
    return "\n".join(out)


def clean(code: str) -> str:
    """The template with every message endorsed: a file with nothing to report."""
    return fill(template(code)[0])


def check(code: str, text: str, **over) -> mg.MessagesGateReport:
    template_text, versions, pythons = template(code)
    arguments = {
        "template_text": template_text,
        "path": path_for(code),
        "author": AUTHOR,
        "known_versions": versions,
        "python_versions": pythons,
        "registry_entry": REGISTRY[code],
    } | over
    return mg.gate_messages_review_file(text, **arguments)


def filler(code: str) -> str:
    """A sentence of the pack with no name in braces: words in the language's own writing."""
    return next(row.text for row in rows(code) if "{" not in row.english)


def another(code: str, position: int) -> str:
    """A sentence that differs from the pack's and keeps every name in braces."""
    return f"{rows(code)[position].text} {filler(code)}"


def with_names(code: str) -> int:
    """The position of a message whose English carries a name in braces and no sentence mark the warnings read."""
    return next(
        position
        for position, row in enumerate(rows(code))
        if PLACEHOLDER.search(row.english) and not set(",;?") & set(row.english)
    )


def named(report: mg.MessagesGateReport, code: str, position: int) -> None:
    """Every finding names the row: its key, and the English message in its detail."""
    row = rows(code)[position]
    for finding in report.findings:
        assert finding.key == row.key, (finding, row.key)
        assert mg.code_span(row.english) in finding.detail, finding.detail


def only(report: mg.MessagesGateReport, check_name: str, severity: str = "fail"):
    """The report holds exactly one finding, of this check and severity."""
    got = [(finding.check, finding.severity) for finding in report.findings]
    assert got == [(check_name, severity)], report.to_markdown()
    assert report.passed is (severity != "fail")
    return report.findings[0]
