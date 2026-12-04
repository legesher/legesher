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
    out ``site-packages``, hidden directories, and any directory named
    ``test``, ``tests`` or ``idle_test``. ``--corpus DIR`` reads every ``.py``
    file under DIR instead, with the same directories left out. A file is in
    the corpus when it reads as UTF-8 and compiles on the running
    interpreter. The report names the interpreter's exact release, the corpus
    and its file count; two runs agree when those match.

The counting rule
    Each file is localized with the pack and read back, by the engine and the
    running interpreter's Python tier. A name counts when it went out as
    written and came back as another word
    (``legesher_core.round_trip.colliding_names``, the same check
    ``legesher translate`` warns with). A name the engine keeps as written
    comes back unchanged and does not count; which places those are is the
    engine's rule, not this script's (some words, such as the word for
    ``import`` after a dot, are read as the keyword even there, and count).
    Per pack the report gives, for the files it could measure:

    - the files whose English read back no longer compiles, and the files
      where it compiles but differs from the original;
    - the files where a name reads as a keyword (hard or soft), as a builtin
      or exception name, or as another word such as ``self``
      (``legesher_core.round_trip.term_kind``, as the CLI words it);
    - the files that come back different with no name to blame (the engine
      changed something else), counted apart;
    - the words responsible, each with what it reads as and its file count.

    A file whose three texts do not tokenize one for one is not measured: on
    Python 3.10 and 3.11 a word with a combining mark is split
    (CORE-2192), and a character the engine rewrites, such as a form feed,
    does it on any version. Shares are over the files measured. Run the
    report on Python 3.12 or later for figures that cover every pack.

Usage::

    uv run python libs/i18n/scripts/collision_exposure.py --lang sv --lang es
    uv run python libs/i18n/scripts/collision_exposure.py --changed-since origin/main
    uv run python libs/i18n/scripts/collision_exposure.py --lang sv --base origin/main
    uv run python libs/i18n/scripts/collision_exposure.py --json

``--changed-since REF`` reports the packs whose files differ between the
working tree and where this branch left REF (``git merge-base REF HEAD``), and
compares each with its words there. ``--base REF`` compares with the words at
REF itself. With no language named, every active pack is reported. Exits 0
whatever it finds; 2 for a reference or corpus that does not exist.
"""

from __future__ import annotations

import argparse
import io
import json
import platform
import subprocess
import sys
import sysconfig
import tarfile
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_SCRIPT_DIR.parent))

from legesher_core import TokenTranslator  # noqa: E402
from legesher_core.round_trip import colliding_names, compiles, term_kind  # noqa: E402
from legesher_core.utils import normalize_newlines  # noqa: E402
from legesher_i18n import LanguagePackLoader, get_active_language_codes  # noqa: E402

#: Where the Python packs live, relative to the repository root.
PACKS_PATH = "libs/i18n/language-packs/python"

#: Directories left out of a corpus (hidden directories are left out too).
SKIPPED_DIRS = frozenset({"site-packages", "test", "tests", "idle_test", "__pycache__"})

_BOM = "\ufeff"


class Unusable(Exception):
    """A reference or a corpus the report cannot use."""


def python_tier() -> str:
    return f"{sys.version_info.major}.{sys.version_info.minor}"


def corpus_files(root: Path) -> list[Path]:
    """Every ``.py`` file under ``root``, outside the directories left out."""
    if not root.is_dir():
        raise Unusable(f"{root} is not a directory")
    return sorted(
        path
        for path in root.rglob("*.py")
        if not any(
            part in SKIPPED_DIRS or part.startswith(".")
            for part in path.relative_to(root).parts[:-1]
        )
    )


def stdlib_corpus() -> tuple[Path, list[Path]]:
    """The default corpus: the running interpreter's standard library."""
    root = Path(sysconfig.get_paths()["stdlib"])
    return root, corpus_files(root)


def read_corpus(paths: list[Path]) -> list[tuple[str, str]]:
    """``(path, text)`` for every file that reads as UTF-8 and compiles."""
    corpus = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        text = normalize_newlines(text).removeprefix(_BOM)
        if compiles(text):
            corpus.append((str(path), text))
    return corpus


@dataclass
class Exposure:
    """What one pack's words cost one corpus."""

    language: str
    #: Which tables were measured: ``working tree`` or a git revision.
    pack_version: str
    files: int = 0
    not_measured: int = 0
    breaks: int = 0
    changes_meaning: int = 0
    keyword_files: int = 0
    builtin_files: int = 0
    other_name_files: int = 0
    other_differences: int = 0
    #: ``"name=reads_as"`` -> the number of files it collides in, most first.
    words: dict[str, int] = field(default_factory=dict)
    #: Why the pack could not be measured, when it could not.
    error: str | None = None

    @property
    def measured(self) -> int:
        return self.files - self.not_measured

    def share(self, count: int) -> str:
        if not self.measured:
            return "n/a"
        return f"{100.0 * count / self.measured:.1f}%"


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
            result.other_differences += 1
            continue
        kinds = {term_kind(item.reads_as, translator.mapper) for item in names}
        result.keyword_files += "keyword" in kinds
        result.builtin_files += "builtin" in kinds
        result.other_name_files += None in kinds
        if compiles(returned):
            result.changes_meaning += 1
        else:
            result.breaks += 1
        words.update({f"{item.name}={item.reads_as}" for item in names})
    result.words = dict(sorted(words.items(), key=lambda pair: (-pair[1], pair[0])))
    return result


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, check=False
    )


def resolve(ref: str, repo: Path) -> str:
    """The commit ``ref`` names; :class:`Unusable` when it names none."""
    found = git(
        repo,
        "rev-parse",
        "--verify",
        "--quiet",
        "--end-of-options",
        f"{ref}^{{commit}}",
    )
    if found.returncode != 0:
        raise Unusable(f"{ref!r} is not a commit in {repo}")
    return found.stdout.decode().strip()


def merge_base(ref: str, repo: Path) -> str:
    """Where this branch left ``ref``: the commit a change is measured from."""
    found = git(repo, "merge-base", resolve(ref, repo), "HEAD")
    if found.returncode != 0:
        raise Unusable(f"{ref!r} and HEAD share no history")
    return found.stdout.decode().strip()


def pack_at(commit: str, language: str, into: Path, repo: Path) -> Path | None:
    """Extract ``language``'s pack directory as it was at ``commit`` (a
    resolved commit); None when the pack did not exist there.

    Extraction always goes through tarfile's ``data`` filter, which refuses
    absolute paths, ``..`` and links that leave the tree. A Python without
    the filters (before 3.10.12 and 3.11.4) cannot extract at all.
    """
    if not hasattr(tarfile, "data_filter"):
        raise RuntimeError(
            "comparing with a revision needs a Python whose tarfile has extraction "
            "filters (3.10.12, 3.11.4 or later)"
        )
    archive = git(
        repo, "archive", "--format=tar", commit, "--", f"{PACKS_PATH}/{language}"
    )
    if archive.returncode != 0:
        return None
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        tar.extractall(into, filter="data")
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


def changed_languages(commit: str, repo: Path) -> list[str]:
    """The active packs whose files differ between ``commit`` and the
    working tree."""
    diff = git(repo, "diff", "--name-only", commit, "--", PACKS_PATH)
    prefix = Path(PACKS_PATH).parts
    codes = set()
    for line in diff.stdout.decode().splitlines():
        parts = Path(line).parts
        if parts[: len(prefix)] == prefix and len(parts) > len(prefix) + 1:
            codes.add(parts[len(prefix)])
    active = set(get_active_language_codes())
    return sorted(code for code in codes if code in active and code != "en")


def _one_line(error: Exception) -> str:
    """An error as one line, so it sits in one table row."""
    return " ".join(str(error).split()) or type(error).__name__


def _measure_one(
    language: str,
    paths: list[str],
    base: str | None,
    base_label: str | None,
    repo: str,
) -> tuple[Exposure, Exposure | None]:
    """One pack now and at ``base``. Never raises: a pack that cannot be
    loaded is a row saying so, so one bad pack does not end the run."""
    corpus = read_corpus([Path(p) for p in paths])
    try:
        now = measure(
            language,
            "working tree",
            TokenTranslator.from_language_pack(language, python_tier()),
            corpus,
        )
    except Exception as error:  # noqa: BLE001 - reported, never raised
        now = Exposure(
            language, "working tree", files=len(corpus), error=_one_line(error)
        )
    if base is None:
        return now, None
    label = base_label or base
    try:
        with tempfile.TemporaryDirectory() as tmp:
            module_dir = pack_at(base, language, Path(tmp), Path(repo))
            if module_dir is None:
                return now, Exposure(
                    language,
                    label,
                    files=len(corpus),
                    error=f"no {language} pack at {label}",
                )
            before = measure(
                language, label, translator_from(module_dir, language), corpus
            )
    except Exception as error:  # noqa: BLE001 - reported, never raised
        before = Exposure(language, label, files=len(corpus), error=_one_line(error))
    return now, before


def _words(words: dict[str, int], limit: int = 4) -> str:
    return ", ".join(f"`{word}` {count}" for word, count in list(words.items())[:limit])


def _row(result: Exposure) -> str:
    if result.error:
        return (
            f"| {result.language} | {result.pack_version} "
            f"| could not measure: {result.error} |"
        )
    return (
        f"| {result.language} | {result.pack_version} "
        f"| {result.breaks} ({result.share(result.breaks)}) "
        f"| {result.changes_meaning} ({result.share(result.changes_meaning)}) "
        f"| {result.keyword_files} | {result.builtin_files} | {result.other_name_files} "
        f"| {result.other_differences} | {result.not_measured} | {_words(result.words)} |"
    )


def report_lines(
    results: list[tuple[Exposure, Exposure | None]], corpus_label: str
) -> list[str]:
    files = results[0][0].files if results else 0
    lines = [
        f"Collision exposure on {corpus_label}: {files} files, "
        f"Python {platform.python_version()}.",
        "Advisory: names in the corpus that a pack's words take. "
        "See the script's docstring for the counting rule.",
        "",
        "| Pack | Words of | Do not compile | Compile but differ | A keyword | A builtin "
        "| Another word | Other differences | Not measured | Words (files) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for now, before in results:
        lines.append(_row(now))
        if before is not None:
            lines.append(_row(before))
    if any(r.not_measured for pair in results for r in pair if r is not None):
        lines.append("")
        lines.append(
            "Not measured: files whose texts do not line up one for one. On Python 3.10 "
            "and 3.11 a word with a combining mark is split (CORE-2192); a character "
            "the engine rewrites, such as a form feed, does it on any version. Shares "
            "are over the files measured."
        )
    for now, before in results:
        if before is None or now.error or before.error:
            continue
        gained = sorted(set(now.words) - set(before.words))
        lost = sorted(set(before.words) - set(now.words))
        lines.append("")
        if now.measured and before.measured:
            change = (
                100.0 * (now.breaks + now.changes_meaning) / now.measured
                - 100.0 * (before.breaks + before.changes_meaning) / before.measured
            )
            lines.append(
                f"{now.language}: files affected {change:+.1f} points against "
                f"{before.pack_version}."
            )
        else:
            lines.append(f"{now.language}: nothing measured to compare.")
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
        help="report the packs changed since this branch left REF, against their words there",
    )
    parser.add_argument(
        "--base",
        metavar="REF",
        help="also measure each pack's words at REF, and compare",
    )
    parser.add_argument(
        "--corpus", type=Path, help="read every .py file under this directory"
    )
    parser.add_argument("--repo", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--jobs", type=int, default=None, help="worker processes")
    parser.add_argument("--json", action="store_true", help="print the figures as JSON")
    args = parser.parse_args(argv)

    repo = args.repo or Path(
        git(_SCRIPT_DIR, "rev-parse", "--show-toplevel").stdout.decode().strip()
        or _SCRIPT_DIR.parents[2]
    )
    try:
        base: str | None = None
        base_label: str | None = None
        start: str | None = None
        if args.base:
            base, base_label = resolve(args.base, repo), args.base
        if args.changed_since:
            start = merge_base(args.changed_since, repo)
            if base is None:
                base = start
                base_label = f"{args.changed_since} (merge base {start[:9]})"
        if args.lang:
            languages = sorted(set(args.lang))
        elif start is not None:
            languages = changed_languages(start, repo)
            if not languages:
                if args.json:
                    print(
                        json.dumps({"python": platform.python_version(), "packs": []})
                    )
                else:
                    print(f"No pack changed since {args.changed_since}.")
                return 0
        else:
            languages = sorted(
                code for code in get_active_language_codes() if code != "en"
            )
        if args.corpus is not None:
            corpus_label = str(args.corpus)
            paths = corpus_files(args.corpus)
        else:
            root, paths = stdlib_corpus()
            corpus_label = f"the standard library at {root}"
    except Unusable as error:
        print(f"collision_exposure: {error}", file=sys.stderr)
        return 2
    names = [str(p) for p in paths]

    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        results = list(
            pool.map(
                _measure_one,
                languages,
                [names] * len(languages),
                [base] * len(languages),
                [base_label] * len(languages),
                [str(repo)] * len(languages),
            )
        )

    if args.json:
        print(
            json.dumps(
                {
                    "corpus": corpus_label,
                    "python": platform.python_version(),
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
