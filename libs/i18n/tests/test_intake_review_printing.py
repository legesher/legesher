"""What a review check prints of what a contributor wrote (CORE-3137).

A report is posted on the pull request, where GitHub renders it. A value a
contributor chose (a cell, a field of the first line, a path, a name in the
description) must reach it inside a code span, where GitHub renders no image,
link or mention. The tests here plant one value in every place a contributor
writes and read the whole report, so a message added later is held to the
same rule without a test of its own.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from legesher_i18n.intake.review_declarations import REQUIRED
from legesher_i18n.intake.review_gate import gate_review_file
from legesher_i18n.intake.review_template import (
    _FIELDS,
    known_pack_versions,
    known_python_versions,
    parse_metadata_line,
)
from tests.review_fixtures import (
    FORMAT_1_CODES,
    PACKS_DIR,
    PR_AUTHOR,
    REGISTRY,
    answer,
    description,
    fill,
    format_1_snapshot,
    reference_text,
    review_path_for,
    shown_as_markdown,
)

CODE = FORMAT_1_CODES[0]
#: What GitHub would render outside a code span: a mention and an image. The
#: backtick ends a code span written by hand around the value, so only a span
#: fenced for what it holds keeps the rest inside.
PLANTED = "x`y @legesher-probe ![p](https://probe.invalid/p.png)"
#: The same for a place that takes no space (a field of the first line, a path).
PLANTED_WORD = PLANTED.replace(" ", "")
MARK = "legesher-probe"

Slot = dict[str, str | None]


def slots() -> Iterator[tuple[str, Slot]]:
    """``(name, gate arguments)`` with the value planted in one place a contributor writes."""
    reference = reference_text(CODE)
    snapshot = format_1_snapshot(CODE)
    reviews = (
        (2, reference, answer(reference), "keywords.if"),
        (1, snapshot, fill(snapshot, {"keywords.and": ("", "✓")}), "keywords.and"),
    )
    for form, template, good, key in reviews:
        base: Slot = {
            "text": good,
            "template": template,
            "path": review_path_for(template, CODE),
            "author": PR_AUTHOR,
            "description": description() if form == 2 else None,
            "editor": PR_AUTHOR if form == 2 else None,
        }
        first, rest = good.split("\n", 1)
        meta = parse_metadata_line(template)
        for field in _FIELDS:
            changed = first.replace(
                f" {field}={getattr(meta, field)} ", f" {field}={PLANTED_WORD} ", 1
            )
            assert changed != first
            yield (
                f"format-{form}-first-line-{field}",
                {**base, "text": f"{changed}\n{rest}"},
            )
        yield (
            f"format-{form}-first-line-another-field",
            {
                **base,
                "text": first.replace(" -->", f" x={PLANTED_WORD} -->") + f"\n{rest}",
            },
        )
        yield (
            f"format-{form}-first-line-replaced",
            {**base, "text": f"{PLANTED}\n{rest}"},
        )

        lines = good.split("\n")
        at = next(i for i, line in enumerate(lines) if line.startswith(f"| `{key}` |"))
        cells = [cell.strip() for cell in lines[at].strip().strip("|").split("|")]
        in_a_span = PLANTED_WORD.replace("`", "")
        for column in range(len(cells)):
            for kind, value in {
                "as-text": PLANTED,
                "in-a-code-span": f"`{in_a_span}`",
                "as-a-key": f"`keywords.{in_a_span}`",
            }.items():
                changed_cells = [*cells[:column], value, *cells[column + 1 :]]
                row = "| " + " | ".join(changed_cells) + " |"
                yield (
                    f"format-{form}-column-{column + 1}-{kind}",
                    {**base, "text": "\n".join([*lines[:at], row, *lines[at + 1 :]])},
                )
        head = next(i for i in range(at, 0, -1) if lines[i].startswith("| Key |"))
        for name, old in {
            "a-header-cell": "| English |",
            "the-header-s-first-cell": "| Key |",
        }.items():
            header = lines[head].replace(old, f"| {PLANTED} |", 1)
            yield (
                f"format-{form}-{name}",
                {
                    **base,
                    "text": "\n".join([*lines[:head], header, *lines[head + 1 :]]),
                },
            )
        notes = "## Notes for Future Updates"
        assert notes in good
        for name, text in {
            "a-heading-renamed": good.replace(notes, f"## {PLANTED}", 1),
            "a-heading-added": good.replace(notes, f"## {PLANTED}\n\n{notes}", 1),
            "a-heading-repeated": f"{good}\n{notes}\n{PLANTED}\n",
            "a-line-added": good.replace(f"\n{notes}", f"\n{PLANTED}\n\n{notes}", 1),
            "the-last-line": f"{good}\n{PLANTED}\n",
            "a-second-metadata-line": (
                f"{good}\n<!-- legesher-review-template: {PLANTED} -->\n"
            ),
        }.items():
            yield f"format-{form}-{name}", {**base, "text": text}
        for name, path in {
            "the-file-name": f"reviews/{CODE}/{PLANTED_WORD}.md",
            "the-folder": f"reviews/{PLANTED_WORD}/{CODE}-x.md",
            "the-suffix": f"reviews/{CODE}/{CODE}-x.{PLANTED_WORD}",
            "the-username-in-a-format-2-name": (
                f"reviews/{CODE}/{CODE}-v{meta.pack_version}-{PLANTED_WORD}.md"
            ),
            "the-version-in-a-format-2-name": (
                f"reviews/{CODE}/{CODE}-v9.9.9{PLANTED_WORD}-{PR_AUTHOR}.md"
            ),
            "the-username-in-a-format-1-name": f"reviews/{CODE}/{CODE}-{PLANTED_WORD}.md",
            "a-folder-above": f"{PLANTED_WORD}/reviews/{CODE}/{CODE}-x.md",
        }.items():
            yield f"format-{form}-path-{name}", {**base, "path": path}
        yield f"format-{form}-the-author", {**base, "author": PLANTED_WORD}
        yield f"format-{form}-the-author-with-spaces", {**base, "author": PLANTED}

        if form == 1:
            rows = {"keywords.and": ("", "✓")}
            for name, text in {
                "the-username": fill(snapshot, rows, username=PLANTED),
                "the-username-without-a-backtick": fill(
                    snapshot, rows, username=in_a_span
                ),
                "the-relationship": fill(snapshot, rows, relationship=PLANTED),
                "the-credit": fill(snapshot, rows, credit=PLANTED),
                "the-credit-name": fill(
                    snapshot, rows, credit=f"this name: `{in_a_span}`"
                ),
            }.items():
                yield f"format-1-{name}", {**base, "text": text}
            boxes = [i for i, line in enumerate(lines) if line.startswith("- [x] ")]
            assert len(boxes) >= 3
            for index in (boxes[0], boxes[1], boxes[-1]):
                for name, line in {
                    "with-words-after": f"{lines[index]} {PLANTED}",
                    "replaced": f"- [x] {PLANTED}",
                }.items():
                    yield (
                        f"format-1-the-box-on-line-{index + 1}-{name}",
                        {
                            **base,
                            "text": "\n".join(
                                [*lines[:index], line, *lines[index + 1 :]]
                            ),
                        },
                    )
            continue

        described = description()
        yield "format-2-the-editor", {**base, "editor": PLANTED_WORD}
        yield (
            "format-2-the-author-and-no-editor",
            {**base, "editor": "", "author": PLANTED_WORD},
        )
        yield "format-2-the-editor-with-spaces", {**base, "editor": PLANTED}
        yield (
            "format-2-the-editor-and-the-author",
            {**base, "editor": f"{PLANTED_WORD}2", "author": PLANTED_WORD},
        )
        for name, text in {
            "the-name-in-its-code-span": description(name=PLANTED),
            "the-name-outside-a-code-span": description(name="n").replace(
                "`n`", PLANTED
            ),
            "a-line-added": f"{described}\n{PLANTED}\n",
            "nothing-else": PLANTED,
        }.items():
            yield f"format-2-description-{name}", {**base, "description": text}
        described_lines = described.split("\n")
        for number, line in enumerate(described_lines):
            if not line.strip():
                continue
            changes = {"with-words-after": f"{line} {PLANTED}"}
            if line.startswith("- ["):
                changes |= {
                    "with-words-before": f"{line[:6]}{PLANTED} {line[6:]}",
                    "replaced": f"{line[:6]}{PLANTED}",
                    "with-its-end-replaced": f"{line[:-3]}{PLANTED[-40:]}",
                }
            for name, changed_line in changes.items():
                changed_description = "\n".join(
                    [
                        *described_lines[:number],
                        changed_line,
                        *described_lines[number + 1 :],
                    ]
                )
                yield (
                    f"format-2-description-line-{number + 1}-{name}",
                    {**base, "description": changed_description},
                )


SLOTS = dict(slots())


def report_of(slot: Slot) -> str:
    return gate_review_file(
        slot["text"],
        template_text=slot["template"],
        path=slot["path"],
        author=slot["author"],
        known_versions=known_pack_versions(PACKS_DIR / CODE, use_git=False),
        python_versions=known_python_versions(PACKS_DIR / CODE),
        registry_entry=REGISTRY[CODE],
        description=slot["description"],
        description_editor=slot["editor"],
    ).to_markdown()


@pytest.mark.parametrize("slot", SLOTS.values(), ids=SLOTS)
def test_what_a_contributor_wrote_is_never_printed_as_markdown(slot: Slot) -> None:
    assert MARK not in shown_as_markdown(report_of(slot))


def test_the_planted_value_reaches_the_reports_it_is_looked_for_in() -> None:
    """The test above proves nothing about a report that never prints the value."""
    printed = [name for name, slot in SLOTS.items() if MARK in report_of(slot)]
    assert len(printed) > len(SLOTS) // 3
    # Each kind of place is among them: the first line, a cell, the path, the
    # author, the editor, and a box of the description.
    for part in (
        "first-line-bcp47",
        "column-5-as-text",
        "path-the-file-name",
        "the-author",
        "format-2-the-editor",
        "description-line",
    ):
        assert any(part in name for name in printed), part


def test_every_statement_of_the_description_has_the_value_planted_in_it() -> None:
    described = description().split("\n")
    for statement in REQUIRED.values():
        (number,) = [n for n, line in enumerate(described) if line.endswith(statement)]
        assert f"format-2-description-line-{number + 1}-replaced" in SLOTS


@pytest.mark.parametrize(
    "markdown, shown",
    [
        ("a `b` c", "a  c"),
        ("a ``b`c`` d `e`", "a  d "),
        # A backtick in a value ends a span written by hand around it.
        ("a `x`y @m` b", "a y @m` b"),
        ("a ``x`y @m`` b", "a  b"),
        ("`a` @m `b`", " @m "),
        ("an opener ``` with no closer `a`", "an opener ``` with no closer "),
        ("`a\n@m`", "`a\n@m`"),
        ("no span", "no span"),
    ],
)
def test_the_code_spans_taken_out_are_the_ones_github_reads(
    markdown: str, shown: str
) -> None:
    assert shown_as_markdown(markdown) == shown
