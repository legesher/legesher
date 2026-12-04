#!/usr/bin/env python3
"""Collision exposure: how many names in real code a pack's words take (CORE-3024).

Advisory, never blocking. A pack word that is also a common name costs every
user of that language: the name is left alone when English code is localized,
and read as the pack's word on the way back. Swedish writes ``in`` as ``i``,
so a loop variable ``i`` comes back as ``in`` and the file no longer compiles.
Whether a natural word is worth that cost is a native speaker's call; this
report puts a number on it, for the packs a change touches, beside the
previous version of each.

The corpus
    Every ``.py`` file of the running interpreter's standard library, leaving
    out ``site-packages`` and any directory named ``test``, ``tests`` or
    ``idle_test``. ``--corpus DIR`` reads every ``.py`` file under DIR
    instead. A file is in the corpus when it reads as UTF-8 and compiles on
    the running interpreter. The report names the interpreter, the corpus and
    its file count; two runs agree when those match.

The counting rule
    Each file is localized with the pack and read back, by the engine and the
    running interpreter's Python tier. A name counts when it went out as
    written and came back as another word
    (``legesher_core.round_trip.colliding_names``, the same check
    ``legesher translate`` warns with). Names the engine keeps as written,
    after a dot, as a keyword-argument name for a builtin's word or as a
    module path, come back unchanged and never count. Per pack the report
    gives:

    - the files where a name reads as a keyword (hard or soft), and where one
      reads as a builtin or exception name;
    - the files whose English read back no longer compiles, and the files
      where it compiles but differs (the meaning changed with no error);
    - the words responsible, each with what it reads as and its file count.

    A file whose tokens do not line up one for one is counted apart, as not
    measured (CPython 3.10 and 3.11 split a word that carries a combining
    mark): run the report on Python 3.12 or later.

Usage::

    uv run python libs/i18n/scripts/collision_exposure.py --lang sv --lang es
    uv run python libs/i18n/scripts/collision_exposure.py --changed-since origin/main
    uv run python libs/i18n/scripts/collision_exposure.py --lang sv --base origin/main
    uv run python libs/i18n/scripts/collision_exposure.py --json

``--changed-since REF`` reports the packs whose files differ from REF and
compares each with its words at REF (``--base`` defaults to REF then). With
no language named, every active pack is reported. Exits 0 whatever it finds.
"""

from __future__ import annotations

import argparse
import io
import json
import keyword
import subprocess
import sys
import sysconfig
import tarfile
import tempfile
import warnings
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_SCRIPT_DIR.parent))

from legesher_core import TokenTranslator  # noqa: E402
from legesher_core.round_trip import colliding_names  # noqa: E402
from legesher_core.utils import normalize_newlines  # noqa: E402
from legesher_i18n import LanguagePackLoader, get_active_language_codes  # noqa: E402

#: Where the Python packs live, relative to the repository root.
PACKS_PATH = "libs/i18n/language-packs/python"

#: Directories of the standard library left out of the default corpus.
SKIPPED_DIRS = frozenset({"site-packages", "test", "tests", "idle_test", "__pycache__"})

_BOM = "﻿"


def python_tier() -> str:
    return f"{sys.version_info.major}.{sys.version_info.minor}"


def corpus_files(root: Path) -> list[Path]:
    """Every ``.py`` file under ``root``, outside the directories left out."""
    return sorted(
        path
        for path in root.rglob("*.py")
        if not SKIPPED_DIRS & set(path.relative_to(root).parts[:-1])
    )


def stdlib_corpus() -> tuple[Path, list[Path]]:
    """The default corpus: the running interpreter's standard library."""
    root = Path(sysconfig.get_paths()["stdlib"])
    return root, corpus_files(root)


def _compiles(text: str) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(text, "<corpus>", "exec")
    except (SyntaxError, ValueError, RecursionError, MemoryError, OverflowError):
        return False
    return True


def read_corpus(paths: list[Path]) -> list[tuple[str, str]]:
    """``(path, text)`` for every file that reads as UTF-8 and compiles."""
    corpus = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        text = normalize_newlines(text).removeprefix(_BOM)
        if _compiles(text):
            corpus.append((str(path), text))
    return corpus


@dataclass
class Exposure:
    """What one pack's words cost one corpus."""

    language: str
    #: Which tables were measured: ``working tree`` or the git revision.
    pack_version: str
    files: int = 0
    keyword_files: int = 0
    builtin_files: int = 0
    breaks: int = 0
    changes_meaning: int = 0
    not_measured: int = 0
    #: ``"name=reads_as"`` -> the number of files it collides in.
    words: dict[str, int] = field(default_factory=dict)

    def share(self, count: int) -> float:
        return 100.0 * count / self.files if self.files else 0.0


def measure(
    language: str,
    pack_version: str,
    translator: TokenTranslator,
    corpus: list[tuple[str, str]],
) -> Exposure:
    """Localize each corpus file with ``translator``, read it back, and count."""
    back = translator.reverse()
    result = Exposure(language=language, pack_version=pack_version, files=len(corpus))
    words: Counter[str] = Counter()
    for _, text in corpus:
        sent = translator.translate_code(text)
        returned = back.translate_code(sent)
        assert isinstance(sent, str) and isinstance(returned, str)
        if returned == text:
            continue
        names = colliding_names(text, sent, returned)
        if names is None:
            result.not_measured += 1
            continue
        if not names:
            continue
        kinds = {
            "keyword"
            if keyword.iskeyword(item.reads_as) or keyword.issoftkeyword(item.reads_as)
            else "builtin"
            for item in names
        }
        result.keyword_files += "keyword" in kinds
        result.builtin_files += "builtin" in kinds
        if _compiles(returned):
            result.changes_meaning += 1
        else:
            result.breaks += 1
        words.update({f"{item.name}={item.reads_as}" for item in names})
    result.words = dict(words.most_common())
    return result


def current_translator(language: str) -> TokenTranslator:
    """A translator over the pack as the working tree (or installed library) has it."""
    return TokenTranslator.from_language_pack(language, python_tier())


def pack_at(ref: str, language: str, into: Path, repo: Path) -> Path | None:
    """Extract ``language``'s pack directory as it was at ``ref``; None when
    the pack did not exist there."""
    archive = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "archive",
            "--format=tar",
            ref,
            f"{PACKS_PATH}/{language}",
        ],
        capture_output=True,
        check=False,
    )
    if archive.returncode != 0:
        return None
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        if hasattr(tarfile, "data_filter"):
            tar.extractall(into, filter="data")
        else:  # pragma: no cover - CPython before 3.10.12 / 3.11.4
            tar.extractall(into)  # noqa: S202 - git's own archive of this repository
    module_dir = into / PACKS_PATH / language / f"legesher_i18n_python_{language}"
    return module_dir if (module_dir / "packs").is_dir() else None


def translator_from(module_dir: Path, language: str) -> TokenTranslator:
    """A translator over the pack tables in ``module_dir`` (a pack directory
    taken from another revision), loaded with inheritance like any pack."""
    loader = LanguagePackLoader()
    # Discovery normally scans the repository and installed packages; here
    # the one pack to load is the extracted copy.
    loader._discovered_packs = {f"python-{language}": module_dir}
    pack = loader.load(language, target="python", version=python_tier())
    return TokenTranslator.from_pack(pack, python_tier())


def changed_languages(ref: str, repo: Path) -> list[str]:
    """The packs whose files differ between ``ref`` and the working tree."""
    diff = subprocess.run(
        ["git", "-C", str(repo), "diff", "--name-only", ref, "--", PACKS_PATH],
        capture_output=True,
        text=True,
        check=True,
    )
    codes = {
        Path(line).relative_to(PACKS_PATH).parts[0]
        for line in diff.stdout.splitlines()
        if line.startswith(PACKS_PATH + "/")
        and len(Path(line).relative_to(PACKS_PATH).parts) > 1
    }
    active = set(get_active_language_codes())
    return sorted(code for code in codes if code in active and code != "en")


def _measure_one(
    language: str, paths: list[str], base: str | None, repo: str
) -> tuple[Exposure, Exposure | None]:
    corpus = read_corpus([Path(p) for p in paths])
    now = measure(language, "working tree", current_translator(language), corpus)
    before = None
    if base is not None:
        with tempfile.TemporaryDirectory() as tmp:
            module_dir = pack_at(base, language, Path(tmp), Path(repo))
            if module_dir is not None:
                before = measure(
                    language, base, translator_from(module_dir, language), corpus
                )
    return now, before


def _words(words: dict[str, int], limit: int = 4) -> str:
    return ", ".join(f"`{word}` {count}" for word, count in list(words.items())[:limit])


def report_lines(
    results: list[tuple[Exposure, Exposure | None]], corpus_label: str
) -> list[str]:
    files = results[0][0].files if results else 0
    lines = [
        f"Collision exposure on {corpus_label}: {files} files, Python {python_tier()}.",
        "Advisory: names in the corpus that a pack's words take. "
        "See the script's docstring for the counting rule.",
        "",
        "| Pack | Version | Do not compile | Compile but differ | A keyword | A builtin | Words (files) |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for now, before in results:
        lines.append(
            f"| {now.language} | {now.pack_version} "
            f"| {now.breaks} ({now.share(now.breaks):.1f}%) "
            f"| {now.changes_meaning} ({now.share(now.changes_meaning):.1f}%) "
            f"| {now.keyword_files} | {now.builtin_files} | {_words(now.words)} |"
        )
        if before is not None:
            lines.append(
                f"| {before.language} | {before.pack_version} "
                f"| {before.breaks} ({before.share(before.breaks):.1f}%) "
                f"| {before.changes_meaning} ({before.share(before.changes_meaning):.1f}%) "
                f"| {before.keyword_files} | {before.builtin_files} | {_words(before.words)} |"
            )
    unmeasured = [now for now, _ in results if now.not_measured]
    if unmeasured:
        lines.append("")
        lines.extend(
            f"{now.language}: {now.not_measured} files not measured, their tokens do not "
            "line up on this interpreter (run on Python 3.12 or later)."
            for now in unmeasured
        )
    for now, before in results:
        if before is None:
            continue
        gained = sorted(set(now.words) - set(before.words))
        lost = sorted(set(before.words) - set(now.words))
        change = now.share(now.breaks + now.changes_meaning) - before.share(
            before.breaks + before.changes_meaning
        )
        lines.append("")
        lines.append(
            f"{now.language}: files affected {change:+.1f} points against {before.pack_version}."
        )
        if gained:
            lines.append(f"  New words taking names: {', '.join(gained)}")
        if lost:
            lines.append(f"  No longer taking names: {', '.join(lost)}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Advisory report: how many names in real code each pack's words take.",
    )
    parser.add_argument(
        "--lang", action="append", default=[], help="a pack to report (repeat)"
    )
    parser.add_argument(
        "--changed-since",
        metavar="REF",
        help="report the packs whose files differ from REF",
    )
    parser.add_argument(
        "--base",
        metavar="REF",
        help="also measure each pack's words at REF, and compare",
    )
    parser.add_argument(
        "--corpus", type=Path, help="read every .py file under this directory"
    )
    parser.add_argument("--jobs", type=int, default=None, help="worker processes")
    parser.add_argument("--json", action="store_true", help="print the figures as JSON")
    args = parser.parse_args(argv)

    repo = Path(
        subprocess.run(
            ["git", "-C", str(_SCRIPT_DIR), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
        or _SCRIPT_DIR.parents[2]
    )
    base = args.base or args.changed_since
    if args.lang:
        languages = sorted(set(args.lang))
    elif args.changed_since:
        languages = changed_languages(args.changed_since, repo)
        if not languages:
            print(f"No pack changed since {args.changed_since}.")
            return 0
    else:
        languages = sorted(code for code in get_active_language_codes() if code != "en")

    if args.corpus is not None:
        corpus_label = str(args.corpus)
        paths = sorted(args.corpus.rglob("*.py"))
    else:
        root, paths = stdlib_corpus()
        corpus_label = f"the standard library at {root}"
    names = [str(p) for p in paths]

    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        results = list(
            pool.map(
                _measure_one,
                languages,
                [names] * len(languages),
                [base] * len(languages),
                [str(repo)] * len(languages),
            )
        )

    if args.json:
        print(
            json.dumps(
                {
                    "corpus": corpus_label,
                    "python": python_tier(),
                    "packs": [
                        {"now": asdict(now), "base": asdict(before) if before else None}
                        for now, before in results
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print("\n".join(report_lines(results, corpus_label)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
