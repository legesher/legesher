"""Generate MESSAGES.md, the messages review template, for every pack that carries messages.

Each ``libs/i18n/language-packs/python/<code>/MESSAGES.md`` lists Python's
error messages and traceback lines in English beside the sentence the pack
ships for each, with a Response sign to give, room for the reviewer's own
sentence and a Comments column. A reviewer copies the file into the
in-your-language repository as
``reviews/<bcp47>/<bcp47>-messages-v<pack-version>-<github-username>.md``,
answers every message and opens a pull request.

The file's shape, and every rule a reader of it can rely on, is defined by
``legesher_i18n.intake.messages_template``, which renders it. This script only
gathers one pack's inputs: its version files, its distribution name and
version from ``pyproject.toml``, and the Python version its words template
(``REFERENCE.md``, ``generate_reference_docs.py``) shows.

A pack with no ``messages`` section gets no file: the English pack carries
none, because English is what Python prints. A ``MESSAGES.md`` left beside
such a pack by an earlier run is removed, so rerunning the generator is always
what brings the files back in line.

A pack that carries messages must have a usable sentence for every message
the template lists. When it does not (a missing entry, one written for
another English wording, a hidden direction character, version files that
disagree), nothing is written for that pack, the pack, the message and the
reason are printed, and the run exits 1 after the other packs are done. A
template is never written with rows missing.

A message that only a Python newer than the pack's newest version file
prints (or only one older than its oldest) is not owed yet: it is not listed,
and it is printed as a note without failing the run.

By default the files are written in place, next to each pack. ``--out DIR``
writes ``DIR/<code>/MESSAGES.md`` instead, which is how
``make check-generated-messages-review`` regenerates into a temporary tree and
diffs against the committed files. ``--languages ar,ja`` restricts the run.

Regeneration is per pack: a template's bytes depend only on its own pack's
version files and version, the English message catalog, the registry entry of
its language, ``messages_review.json`` and the rendering module. Nothing else
repo-wide goes in, so changing one pack rewrites one template.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate_reference_docs import (  # noqa: E402
    PACKS_DIR,
    find_packs_dir,
    load_languages,
    newest_python,
    pack_distribution_name,
    pack_version_from_pyproject,
    version_layers,
)
from legesher_i18n.intake.messages_template import (  # noqa: E402
    EnglishMessage,
    MessagesView,
    build_messages_view,
    english_messages,
    load_review_text,
    render_messages_template,
)

FILE_NAME = "MESSAGES.md"


def load_messages_view(
    code: str,
    *,
    packs_root: Path | None = None,
    registry: Mapping[str, Mapping[str, Any]] | None = None,
    english: Sequence[EnglishMessage] | None = None,
    review_text: Mapping[str, Any] | None = None,
) -> MessagesView:
    """Build the messages view of one pack from the files under *packs_root*.

    *packs_root* defaults to ``PACKS_DIR``, read when the call is made.
    """
    languages = registry if registry is not None else load_languages()
    root = packs_root if packs_root is not None else PACKS_DIR
    pack_root = root / code
    layers = version_layers(find_packs_dir(code, root))
    return build_messages_view(
        code,
        pack_name=pack_distribution_name(pack_root),
        pack_version=pack_version_from_pyproject(pack_root),
        python=newest_python([stem for stem, _ in layers]),
        layers=layers,
        english=english,
        review_text=review_text,
        registry=languages,
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line; with no arguments the files are written in place."""
    parser = argparse.ArgumentParser(
        description=(
            "Generate MESSAGES.md, the messages review template, for every "
            "pack that carries messages."
        )
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        metavar="DIR",
        help=(
            f"write DIR/<code>/{FILE_NAME} instead of the in-tree files; "
            "make check-generated-messages-review uses this to diff a fresh "
            "regeneration against the committed files"
        ),
    )
    parser.add_argument(
        "--languages",
        default=None,
        metavar="CODES",
        help="comma-separated registry codes to generate (default: every registry language)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Generate MESSAGES.md for every registry language that carries messages."""
    args = parse_args(argv)
    out_root = args.out if args.out is not None else PACKS_DIR
    languages = load_languages()
    codes = sorted(languages)
    if args.languages:
        codes = [code.strip() for code in args.languages.split(",") if code.strip()]
        unknown = [code for code in codes if code not in languages]
        if unknown:
            raise SystemExit(f"not in the language registry: {', '.join(unknown)}")

    english = english_messages()
    review_text = load_review_text()
    generated: list[str] = []
    without: list[str] = []
    removed: list[str] = []
    unserved: list[str] = []
    errors: list[str] = []

    for code in codes:
        try:
            view = load_messages_view(
                code, registry=languages, english=english, review_text=review_text
            )
            output_path = out_root / code / FILE_NAME
            if view.lacking:
                # Named and failed on, never written with rows missing.
                errors.extend(
                    f"  {code} ({view.pack_name}): {problem}"
                    for problem in view.lacking
                )
                continue
            unserved.extend(f"  {code}: {wording}" for wording in view.unserved)
            if not view.rows:
                without.append(code)
                if output_path.is_file():
                    output_path.unlink()
                    removed.append(f"{code}/{FILE_NAME}")
                continue
            if args.out is not None:
                output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                render_messages_template(view, review_text), encoding="utf-8"
            )
            generated.append(
                f"  {code}: {view.name} {view.pack_version} ({len(view.rows)} messages)"
            )
        except Exception as e:  # noqa: BLE001 - every language is reported, then the run fails
            errors.append(f"  {code}: Error - {e}")

    print(f"Generated {len(generated)} {FILE_NAME} files:")
    for line in generated:
        print(line)
    if without:
        print(f"\nNo messages to list ({len(without)}): {', '.join(without)}")
    if removed:
        print(f"\nRemoved, the pack carries no messages ({len(removed)}):")
        for path in removed:
            print(f"  {path}")
    if unserved:
        print(
            f"\nNot listed, no version file of the pack serves a Python that "
            f"prints it ({len(unserved)}):"
        )
        for line in unserved:
            print(line)
    if errors:
        print(f"\nErrors ({len(errors)}), no file written for these packs:")
        for line in errors:
            print(line)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
