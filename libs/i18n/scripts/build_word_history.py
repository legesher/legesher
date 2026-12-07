#!/usr/bin/env python3
"""Add each pack's current release to its word history (CORE-1893).

A release of the language packs carries, for every pack, the words of every
release so far (``legesher_i18n.word_history``). This script brings a
history directory up to date with a pack tree: for each pack, it reads the
release number and the words the loader serves, and adds them to the pack's
history file. A release already in the history must have the same words; a
release's words never change.

    python libs/i18n/scripts/build_word_history.py \\
        --packs-root libs/i18n/language-packs \\
        --history-dir build/history

``--previous`` names the history the last release carried, read and left
unchanged; without it, ``--history-dir`` is read and updated in place.

Run it on the Python the release tooling uses: a tier whose identifiers the
running interpreter's Unicode tables reject cannot be read, and the script
stops rather than write a history without it.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from legesher_i18n.word_history import (
    WordHistory,
    WordHistoryError,
    add_release,
    dump_history,
    history_path,
    new_history,
    words_of_pack,
)


def pack_directories(packs_root: Path) -> list[tuple[str, str, Path]]:
    """``(target, language, module directory)`` for every pack in the tree."""
    found = []
    for target_dir in sorted(p for p in packs_root.iterdir() if p.is_dir()):
        for lang_dir in sorted(p for p in target_dir.iterdir() if p.is_dir()):
            module = lang_dir / f"legesher_i18n_{target_dir.name}_{lang_dir.name}"
            if (module / "packs").is_dir():
                found.append((target_dir.name, lang_dir.name, module))
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--packs-root", type=Path, required=True)
    parser.add_argument("--history-dir", type=Path, required=True)
    parser.add_argument("--previous", type=Path, default=None)
    args = parser.parse_args(argv)

    previous_root = args.previous or args.history_dir
    try:
        for target, language, module in pack_directories(args.packs_root):
            source = history_path(previous_root, language, target)
            history = (
                WordHistory.load(source).data
                if source.exists()
                else new_history(language, target)
            )
            release, words = words_of_pack(module, language, target)
            updated = add_release(history, release, words)
            destination = history_path(args.history_dir, language, target)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(
                dump_history(updated), encoding="utf-8", newline="\n"
            )
            print(f"{target} {language} {release}")
    except WordHistoryError as exc:
        print(f"build_word_history: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
