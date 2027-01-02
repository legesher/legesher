"""What a review check prints of what a contributor wrote (CORE-3137).

A report is posted on the pull request, where GitHub renders it. A value a
contributor chose (a cell, a field of the first line, a path, a name in the
description) must reach it inside a code span, where GitHub renders no image,
link or mention. The tests here plant a value in each place :func:`slots`
lists and read the whole report, so a message one of those places reaches is
held to the rule without a test of its own. A message none of them reaches
is not: its own test has to plant the value. Two values are planted, because
each shows what the other cannot (:data:`PLANTED_VALUES`).
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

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
#: What GitHub would render outside a code span: a mention and an image.
#:
#: The first value holds a backtick, which ends a code span written by hand
#: around the value: only a span fenced for what it holds keeps the rest
#: inside. The second holds none. A message that prints a value with no code
#: span at all can hide the first one: its backtick pairs with a code span
#: later on the line, and GitHub takes the mention out with it. Nothing hides
#: the second.
PLANTED_VALUES = {
    "with-a-backtick": "x`y @legesher-probe ![p](https://probe.invalid/p.png)",
    "without-a-backtick": "xy @legesher-probe ![p](https://probe.invalid/p.png)",
}
MARK = "legesher-probe"

Slot = dict[str, Any]


def slots(planted: str) -> Iterator[tuple[str, Slot]]:
    """``(name, gate arguments)`` with *planted* in one place a contributor writes."""
    # The same for a place that takes no space (a field of the first line, a path).
    word = planted.replace(" ", "")
    # The same again for one part of a path: the address in the value holds
    # slashes, which make a file name a run of folders.
    part = word.split("(")[0] + "(p.png)"
    # The end of the value, from its mention on.
    tail = planted[planted.index("@") :]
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
            "registry_entry": REGISTRY[CODE],
        }
        first, rest = good.split("\n", 1)
        meta = parse_metadata_line(template)
        for field in _FIELDS:
            changed = first.replace(
                f" {field}={getattr(meta, field)} ", f" {field}={word} ", 1
            )
            assert changed != first
            yield (
                f"format-{form}-first-line-{field}",
                {**base, "text": f"{changed}\n{rest}"},
            )
            if field == "code":
                # As the command finds it: the registry has no such code.
                yield (
                    f"format-{form}-first-line-code-not-in-the-registry",
                    {**base, "text": f"{changed}\n{rest}", "registry_entry": None},
                )
        yield (
            f"format-{form}-first-line-another-field",
            {
                **base,
                "text": first.replace(" -->", f" x={word} -->") + f"\n{rest}",
            },
        )
        yield (
            f"format-{form}-first-line-replaced",
            {**base, "text": f"{planted}\n{rest}"},
        )

        lines = good.split("\n")
        at = next(i for i, line in enumerate(lines) if line.startswith(f"| `{key}` |"))
        cells = [cell.strip() for cell in lines[at].strip().strip("|").split("|")]
        in_a_span = word.replace("`", "")
        # The columns a reviewer fills come after the template's own, which
        # end at Applies to.
        header = next(
            line for line in reversed(lines[:at]) if line.startswith("| Key |")
        )
        own = [cell.strip() for cell in header.strip().strip("|").split("|")].index(
            "Applies to"
        )
        for column in range(len(cells)):
            kinds = {
                "as-text": planted,
                "in-a-code-span": f"`{in_a_span}`",
                "as-a-key": f"`keywords.{in_a_span}`",
            }
            if column > own:
                kinds |= {
                    "as-a-hashtag": f"#{planted}",
                    "as-a-hashtag-in-a-code-span": f"`#{in_a_span}`",
                }
            if "`" in word:
                # A message writes a row's key between two backticks by hand,
                # so a cell that holds one inside must never be read as a key.
                kinds["as-a-key-that-holds-a-backtick"] = f"`keywords.{word}`"
            for kind, value in kinds.items():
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
            header = lines[head].replace(old, f"| {planted} |", 1)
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
            "a-heading-renamed": good.replace(notes, f"## {planted}", 1),
            "a-heading-added": good.replace(notes, f"## {planted}\n\n{notes}", 1),
            "a-heading-repeated": f"{good}\n{notes}\n{planted}\n",
            "a-line-added": good.replace(f"\n{notes}", f"\n{planted}\n\n{notes}", 1),
            "the-last-line": f"{good}\n{planted}\n",
            "a-second-metadata-line": (
                f"{good}\n<!-- legesher-review-template: {planted} -->\n"
            ),
        }.items():
            yield f"format-{form}-{name}", {**base, "text": text}
        for name, path in {
            "the-file-name": f"reviews/{CODE}/{word}.md",
            "the-folder": f"reviews/{word}/{CODE}-x.md",
            "the-suffix": f"reviews/{CODE}/{CODE}-x.{word}",
            "the-username-in-a-format-2-name": (
                f"reviews/{CODE}/{CODE}-v{meta.pack_version}-{word}.md"
            ),
            "the-version-in-a-format-2-name": (
                f"reviews/{CODE}/{CODE}-v9.9.9{word}-{PR_AUTHOR}.md"
            ),
            "the-username-in-a-format-1-name": f"reviews/{CODE}/{CODE}-{word}.md",
            "a-folder-above": f"{word}/reviews/{CODE}/{CODE}-x.md",
            "the-file-name-as-one-part": f"reviews/{CODE}/{part}.md",
            "the-folder-as-one-part": f"reviews/{part}/{CODE}-x.md",
            "the-suffix-as-one-part": f"reviews/{CODE}/{CODE}-x.{part}",
            "the-username-as-one-part-of-a-format-2-name": (
                f"reviews/{CODE}/{CODE}-v{meta.pack_version}-{part}.md"
            ),
            "the-username-after-a-version-the-pin-does-not-have": (
                f"reviews/{CODE}/{CODE}-v9.9.9-{part}.md"
            ),
            "the-version-as-one-part-of-a-format-2-name": (
                f"reviews/{CODE}/{CODE}-v9.9.9{part}-{PR_AUTHOR}.md"
            ),
            "the-username-as-one-part-of-a-format-1-name": (
                f"reviews/{CODE}/{CODE}-{part}.md"
            ),
            "a-folder-above-as-one-part": f"{part}/reviews/{CODE}/{CODE}-x.md",
        }.items():
            yield f"format-{form}-path-{name}", {**base, "path": path}
        yield f"format-{form}-the-author", {**base, "author": word}
        yield f"format-{form}-the-author-with-spaces", {**base, "author": planted}

        if form == 1:
            rows = {"keywords.and": ("", "✓")}
            for name, text in {
                "the-username": fill(snapshot, rows, username=planted),
                "the-username-without-a-backtick": fill(
                    snapshot, rows, username=in_a_span
                ),
                "the-relationship": fill(snapshot, rows, relationship=planted),
                "the-credit": fill(snapshot, rows, credit=planted),
                "the-credit-name": fill(
                    snapshot, rows, credit=f"this name: `{in_a_span}`"
                ),
            }.items():
                yield f"format-1-{name}", {**base, "text": text}
            boxes = [i for i, line in enumerate(lines) if line.startswith("- [x] ")]
            assert len(boxes) >= 3
            for index in (boxes[0], boxes[1], boxes[-1]):
                for name, line in {
                    "with-words-after": f"{lines[index]} {planted}",
                    "replaced": f"- [x] {planted}",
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
        yield "format-2-the-editor", {**base, "editor": word}
        yield (
            "format-2-the-author-and-no-editor",
            {**base, "editor": "", "author": word},
        )
        yield "format-2-the-editor-with-spaces", {**base, "editor": planted}
        yield (
            "format-2-the-editor-and-the-author",
            {**base, "editor": f"{word}2", "author": word},
        )
        for name, text in {
            "the-name-in-its-code-span": description(name=planted),
            "the-name-outside-a-code-span": description(name="n").replace(
                "`n`", planted
            ),
            "a-line-added": f"{described}\n{planted}\n",
            "nothing-else": planted,
        }.items():
            yield f"format-2-description-{name}", {**base, "description": text}
        described_lines = described.split("\n")
        for number, line in enumerate(described_lines):
            if not line.strip():
                continue
            changes = {"with-words-after": f"{line} {planted}"}
            if line.startswith("- ["):
                changes |= {
                    "with-words-before": f"{line[:6]}{planted} {line[6:]}",
                    "replaced": f"{line[:6]}{planted}",
                    "with-its-end-replaced": f"{line[:-3]}{tail}",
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


SLOTS = {
    f"{name}-{kind}": slot
    for kind, planted in PLANTED_VALUES.items()
    for name, slot in slots(planted)
}


def report_of(slot: Slot) -> str:
    return gate_review_file(
        slot["text"],
        template_text=slot["template"],
        path=slot["path"],
        author=slot["author"],
        known_versions=known_pack_versions(PACKS_DIR / CODE, use_git=False),
        python_versions=known_python_versions(PACKS_DIR / CODE),
        registry_entry=slot["registry_entry"],
        description=slot["description"],
        description_editor=slot["editor"],
    ).to_markdown()


@pytest.mark.parametrize("slot", SLOTS.values(), ids=SLOTS)
def test_what_a_contributor_wrote_is_never_printed_as_markdown(slot: Slot) -> None:
    assert MARK not in shown_as_markdown(report_of(slot))


@pytest.mark.parametrize("kind", PLANTED_VALUES)
def test_the_planted_value_reaches_the_reports_it_is_looked_for_in(kind: str) -> None:
    """The test above proves nothing about a report that never prints the value."""
    mine = {name: slot for name, slot in SLOTS.items() if name.endswith(f"-{kind}")}
    printed = [name for name, slot in mine.items() if MARK in report_of(slot)]
    assert len(printed) > len(mine) // 3
    # Each kind of place is among them: the first line, a code the registry
    # does not have, a cell, a hashtag in Suggested, the path, the author, the
    # editor, and a box of the description.
    for part in (
        "first-line-bcp47",
        "first-line-code-not-in-the-registry",
        "column-5-as-text",
        "format-2-column-6-as-a-hashtag",
        "path-the-file-name",
        "the-author",
        "format-2-the-editor",
        "description-line",
    ):
        assert any(part in name for name in printed), part


def test_a_value_printed_with_no_code_span_is_seen_whatever_else_is_on_its_line() -> (
    None
):
    """Why two values are planted: a later code span hides the one with a backtick."""
    raw = "the row {} is not `keywords.if`"
    with_one, without = PLANTED_VALUES.values()
    assert MARK not in shown_as_markdown(raw.format(with_one))
    assert MARK in shown_as_markdown(raw.format(without))
    # A span written by hand around the value is the other way round.
    by_hand = "the row `{}` is not a key"
    assert MARK in shown_as_markdown(by_hand.format(with_one))
    assert MARK not in shown_as_markdown(by_hand.format(without))


def test_every_statement_of_the_description_has_the_value_planted_in_it() -> None:
    described = description().split("\n")
    for statement in REQUIRED.values():
        (number,) = [n for n, line in enumerate(described) if line.endswith(statement)]
        for kind in PLANTED_VALUES:
            assert f"format-2-description-line-{number + 1}-replaced-{kind}" in SLOTS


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
