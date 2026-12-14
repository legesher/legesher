"""``legesher migrate``: move a project's code to another release of a pack's words.

A project's code is stored in its author's language, with the words of the
pack release it was written in, which ``pack_versions`` in
``.legesher/config.yml`` names (CORE-1893). When a release changes a word,
this command moves the code: it reads each file with the release the
project names and writes it with the release asked for.

    legesher migrate src/ --lang sv --to 0.0.6
    legesher migrate . --lang sv --to latest --write

- Without ``--write`` it lists what would change and every conflict, and
  writes nothing.
- With ``--write`` it writes every file or none, then sets the project's
  ``pack_versions`` entry to the release it moved to.
- A conflict is a name whose English reading the new words would change. It
  is reported with its file, line and column, what it would read as, and a
  name to use instead; the author renames it. The command exits 1 when there
  is any conflict, and writes nothing.
- The release the code is written in is ``--from``, else the project's
  entry. When neither names one, it is found from the files: each is read
  with every release's words this installation carries, and the releases
  that read it are kept. Where two read a file differently, the command says
  so and asks for ``--from``.
- The words of releases other than the installed one come from the word
  history the installed language packs carry.

Only files written in the language move: a file whose keywords are English is
left as it is. Strings, comments and docstrings are never changed.
"""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

import click

from legesher.config import (
    find_project_config,
    read_config_file,
    set_pack_version,
    usable_pack_versions,
)
from legesher.fstring_fields import unread_pack_words
from legesher.pack_version_check import display_path
from legesher_core import TokenTranslator
from legesher_core.migration import TextMigration, migrate_text, reads_in_pieces
from legesher_core.round_trip import compiles, term_kind
from legesher_core.stored_form import ENGLISH, block_language, keyword_table
from legesher_i18n import CANONICAL_LANGUAGE, PACK_VERSION_PATTERN
from legesher_i18n.exceptions import LanguagePackError
from legesher_i18n.language_registry import (
    get_active_language_codes,
    get_language_name,
)
from legesher_i18n.word_history import (
    ReleaseWords,
    WordHistory,
    WordHistoryError,
    installed_words,
    load_history,
    release_key,
    serve_tier,
)

#: Directories never searched for code: tools' and environments' own trees.
SKIPPED_DIRECTORIES = frozenset({"__pycache__", "node_modules", "site-packages"})


def running_python() -> str:
    return f"{sys.version_info.major}.{sys.version_info.minor}"


class Releases:
    """The releases of one language's words this installation can read: the
    installed pack's, and every one its word history carries."""

    def __init__(self, language: str, python_version: str) -> None:
        self.language = language
        self.python_version = python_version
        self.installed = installed_words(language, python_version)
        self.history: WordHistory | None = load_history(language)
        known = {self.installed.release}
        #: History releases with no tier for this Python, which it cannot read.
        self.unservable: list[str] = []
        if self.history is not None:
            for release in self.history.releases():
                if serve_tier(self.history.tiers(release), python_version):
                    known.add(release)
                elif release != self.installed.release:
                    self.unservable.append(release)
        self.known = sorted(known, key=release_key)
        self._translators: dict[str, TokenTranslator] = {}

    def words(self, release: str) -> ReleaseWords:
        if release == self.installed.release:
            return self.installed
        if self.history is None or release not in self.history:
            raise WordHistoryError(self.unknown(release))
        return self.history.words(release, self.python_version)

    def translator(self, release: str) -> TokenTranslator:
        """English to ``release``'s words, for this Python tier."""
        if release not in self._translators:
            pack = self.words(release).as_pack()
            self._translators[release] = TokenTranslator.from_pack(
                pack, self.python_version
            )
        return self._translators[release]

    def groups(self) -> list[list[str]]:
        """The known releases, those with the same words together."""
        by_words: dict[str, list[str]] = {}
        for release in self.known:
            if self.history is not None and release in self.history:
                key = self.history.digest(release) or release
            else:
                key = f"installed:{release}"
            by_words.setdefault(key, []).append(release)
        return list(by_words.values())

    def unknown(self, release: str) -> str:
        name = get_language_name(self.language)
        if release in self.unservable:
            return (
                f"{name} {release} has no words for Python {self.python_version}; "
                "run the migration on a Python that release supports"
            )
        return (
            f"this installation carries no words for {name} {release}; it reads "
            f"{', '.join(self.known)}"
        )


@dataclass
class FileResult:
    path: Path
    shown: str
    text: str = ""
    bom: str = ""
    skipped: str | None = None
    migration: TextMigration | None = None
    problems: list[str] = field(default_factory=list)
    reads_as: list[str] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        return (
            self.migration is not None
            and self.migration.ok
            and not self.problems
            and self.migration.text != self.text
        )


def _python_files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    found: list[Path] = []
    for root, directories, files in os.walk(path):
        here = Path(root)
        directories[:] = sorted(
            name
            for name in directories
            if not name.startswith(".")
            and name not in SKIPPED_DIRECTORIES
            and not (here / name / "pyvenv.cfg").exists()
            and not (here / name).is_symlink()
        )
        for name in sorted(files):
            candidate = here / name
            if name.endswith(".py") and not candidate.is_symlink():
                found.append(candidate)
    return found


def _shown(path: Path) -> str:
    return display_path(path)


def _read(result: FileResult) -> None:
    try:
        data = result.path.read_bytes()
        text = data.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        result.skipped = f"not read ({type(exc).__name__}); left as it is"
        return
    if text.startswith("\ufeff"):
        result.bom, text = "\ufeff", text[1:]
    result.text = text


def _reading_releases(text: str, releases: Releases) -> list[list[str]]:
    """The groups of releases that read ``text``, one group per distinct
    English reading."""
    readings: dict[str, list[str]] = {}
    for group in releases.groups():
        reader = releases.translator(group[0]).reverse()
        english = reader.translate_code(text)
        assert isinstance(english, str)
        if compiles(english):
            readings.setdefault(english, []).extend(group)
    return [sorted(group, key=release_key) for group in readings.values()]


def _reads_with(text: str, release: str, releases: Releases) -> bool:
    english = releases.translator(release).reverse().translate_code(text)
    assert isinstance(english, str)
    return compiles(english)


def _other_language(text: str, language: str) -> str | None:
    """Another installed language a file is written in, judged by its
    keywords, or None. Asked only of a file that does not read as
    ``language``, so a project that keeps code in two languages is not
    stopped by the one it is not moving."""
    english = keyword_table(ENGLISH)
    for code in get_active_language_codes():
        if code in (language, CANONICAL_LANGUAGE):
            continue
        try:
            table = keyword_table(code)
        except LanguagePackError:
            continue
        if block_language(text, [english, table]) == code:
            return code
    return None


def _unread_fstring_words(text: str, releases: Releases) -> list:
    """Words of any known release inside f-string braces this Python leaves
    as written (3.10, 3.11), which is why such a file does not read here."""
    for group in releases.groups():
        reader = releases.translator(group[0]).reverse()
        words = unread_pack_words(text, reader.mapper)
        if words:
            return words
    return []


def _fstring_problems(
    text: str, source: str, target: str, releases: Releases
) -> list[str]:
    """Words inside f-string braces this Python cannot change (3.10, 3.11)."""
    if source == target:
        return []
    read_old = releases.translator(source).reverse()
    new = releases.translator(target)
    problems = []
    for word in unread_pack_words(text, read_old.mapper):
        mapper = new.mapper
        rewritten = (
            mapper.get_keyword(word.reads_as)
            or mapper.get_builtin(word.reads_as)
            or mapper.get_implicit_param(word.reads_as)
        )
        if rewritten != word.word:
            problems.append(
                f"{word.line}:{word.column}: '{word.word}' ({word.reads_as}) is inside "
                f"an f-string's braces, which this Python reads as text, so it cannot "
                f"become '{rewritten}'; run the migration on Python 3.12 or later"
            )
    return problems


def _does_not_read(result: FileResult, releases: Releases, name: str) -> None:
    """Say why a file reads with no release here, or leave a file in
    another language as it is."""
    hidden = _unread_fstring_words(result.text, releases)
    if hidden:
        result.problems.extend(
            f"{word.line}:{word.column}: '{word.word}' ({word.reads_as}) is inside an "
            "f-string's braces, which this Python reads as text, so the file cannot "
            "be read or moved here; run the migration on Python 3.12 or later"
            for word in hidden
        )
        return
    other = _other_language(result.text, releases.language)
    if other is not None:
        result.skipped = f"written in {get_language_name(other)}; left as it is"
        return
    result.problems.append(
        f"does not read as {name} with any release this installation carries"
    )


def _conflict_line(
    result: FileResult, conflict, releases: Releases, target: str
) -> str:
    name = get_language_name(releases.language)
    where = f"{result.shown}:{conflict.line}:{conflict.column}"
    if not conflict.name:
        return (
            f"{where}: the English this file reads as changes here with {name} {target}"
        )
    kind = term_kind(conflict.reads_as, releases.translator(target).mapper)
    what = f"the {kind} '{conflict.reads_as}'" if kind else f"'{conflict.reads_as}'"
    return (
        f"{where}: the name '{conflict.name}' would read as {what} with {name} "
        f"{target}; rename it, for example to '{conflict.suggestion}'"
    )


def _write_all(results: list[FileResult], finish) -> None:
    """Write every changed file and then ``finish()``, or, when any step
    fails, leave every file as it was."""
    done: list[tuple[Path, bytes]] = []
    temporary: Path | None = None
    try:
        for result in results:
            if not result.changed:
                continue
            assert result.migration is not None
            original = result.path.read_bytes()
            temporary = result.path.with_name(f".{result.path.name}.legesher-migrate")
            temporary.write_bytes((result.bom + result.migration.text).encode("utf-8"))
            shutil.copymode(result.path, temporary)
            os.replace(temporary, result.path)
            temporary = None
            done.append((result.path, original))
        finish()
    except BaseException:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        for path, original in reversed(done):
            path.write_bytes(original)
        raise


@click.command(name="migrate")
@click.argument("path", type=click.Path(exists=True), default=".")
@click.option(
    "--lang", "language", required=True, help="The language of the code (sv)."
)
@click.option(
    "--to",
    "target",
    required=True,
    help="The release to move to (0.0.6), or 'latest', the installed one.",
)
@click.option(
    "--from",
    "source",
    default=None,
    help="The release the code is written in (default: the project's pack_versions entry).",
)
@click.option(
    "--write",
    is_flag=True,
    help="Write the files and the project's entry; needs the whole project.",
)
def migrate(
    path: str, language: str, target: str, source: str | None, write: bool
) -> None:
    """Move code to another release of a language pack's words.

    Reads every Python file under PATH with the release the code is written
    in and writes it with the release given by --to. Lists the changes and
    every conflict; writes only with --write, all files or none, and then
    records the new release in the project's pack_versions. --write takes the
    project's whole directory, so its entry never names a release some of its
    code is not in.

    \b
    Examples:
        $ legesher migrate . --lang sv --to 0.0.6
        $ legesher migrate . --lang sv --to latest --write
    """
    prefix = "legesher migrate: "
    if language == CANONICAL_LANGUAGE:
        raise click.UsageError("English code is Python's own words; it never moves")
    if target != "latest" and not PACK_VERSION_PATTERN.match(target):
        raise click.UsageError(f"--to {target!r} is not a release number or 'latest'")
    if source is not None and not PACK_VERSION_PATTERN.match(source):
        raise click.UsageError(f"--from {source!r} is not a release number")
    try:
        releases = Releases(language, running_python())
    except (LanguagePackError, WordHistoryError) as exc:
        click.echo(f"{prefix}{exc}", err=True)
        sys.exit(2)
    name = get_language_name(language)

    if target == "latest":
        target = releases.installed.release
    for release in (target, source):
        if release is not None and release not in releases.known:
            click.echo(f"{prefix}{releases.unknown(release)}", err=True)
            sys.exit(2)

    root = Path(path)
    config_path = find_project_config(root if root.is_dir() else root.parent)
    entry = None
    if config_path is not None:
        data, problem = read_config_file(config_path)
        if problem is not None:
            click.echo(f"{prefix}cannot use {config_path}: {problem}", err=True)
            sys.exit(2)
        entries, unusable = usable_pack_versions((data or {}).get("pack_versions"))
        if unusable is not None:
            click.echo(
                f"{prefix}pack_versions in {display_path(config_path)} has entries "
                f"that cannot be read: {unusable}; fix them first",
                err=True,
            )
            sys.exit(2)
        entry = entries.get(language)
        project = Path(os.path.abspath(config_path)).parent.parent
        if write and root.resolve() != project.resolve():
            click.echo(
                f"{prefix}--write moves the whole project, so its pack_versions entry "
                f"never names a release some of its code is not in; run it on "
                f"{display_path(project)}",
                err=True,
            )
            sys.exit(2)

    named_by = None
    if source is not None:
        named_by = "--from"
    elif entry is not None:
        if entry not in releases.known:
            click.echo(f"{prefix}{releases.unknown(entry)}", err=True)
            sys.exit(2)
        source, named_by = entry, f"pack_versions in {display_path(config_path)}"

    results = [FileResult(file, _shown(file)) for file in _python_files(root)]
    for result in results:
        _read(result)
        if result.skipped is not None:
            continue
        try:
            if reads_in_pieces(result.text):
                # Before 3.12 the tokenizer splits words with combining
                # marks, so the words cannot be told: refuse rather than
                # leave the file and record a release it is not in.
                result.problems.append(
                    "this Python reads some of its words in pieces, so they "
                    "cannot be matched one for one; run the migration on "
                    "Python 3.12 or later"
                )
            elif source is not None:
                # The declared release always wins: the file must read with
                # it, whatever other releases make of it.
                if not _reads_with(result.text, source, releases):
                    groups = _reading_releases(result.text, releases)
                    if groups:
                        shown = ", ".join(r for group in groups for r in group)
                        result.problems.append(
                            f"reads as {name} {shown}, not {source} ({named_by})"
                        )
                    else:
                        _does_not_read(result, releases, name)
            else:
                groups = _reading_releases(result.text, releases)
                if len(groups) > 1:
                    shown = "; ".join(", ".join(group) for group in groups)
                    result.problems.append(
                        f"reads as {name} under more than one release, differently "
                        f"({shown}); pass --from with the release it is written in"
                    )
                elif groups:
                    result.reads_as = groups[0]
                else:
                    _does_not_read(result, releases, name)
        except (LanguagePackError, WordHistoryError, ValueError, UnicodeError) as exc:
            result.problems.append(f"cannot be read ({exc})")

    readable = [r for r in results if r.skipped is None and not r.problems]
    if source is None:
        sets = [set(r.reads_as) for r in readable if r.reads_as]
        common = set.intersection(*sets) if sets else {releases.installed.release}
        if not common:
            click.echo(
                f"{prefix}the files read as different releases of {name}; pass --from",
                err=True,
            )
            for result in readable:
                if result.reads_as:
                    click.echo(
                        f"  {result.shown}: reads as {', '.join(result.reads_as)}",
                        err=True,
                    )
            sys.exit(1)
        source = max(common, key=release_key)
        named_by = "found from the files"

    if source != target:
        for result in readable:
            result.problems.extend(
                _fstring_problems(result.text, source, target, releases)
            )
            result.migration = migrate_text(
                result.text, releases.translator(source), releases.translator(target)
            )
            if result.migration.unreadable is not None:
                result.problems.append(result.migration.unreadable)

    click.echo(
        f"{prefix}{name} {source} ({named_by}) to {target}, {len(results)} file(s)"
    )
    conflicts = 0
    for result in results:
        if result.skipped is not None:
            click.echo(f"  {result.shown}: {result.skipped}")
            continue
        for problem in result.problems:
            click.echo(f"  {result.shown}: {problem}")
        if result.migration is not None:
            for conflict in result.migration.conflicts:
                click.echo(f"  {_conflict_line(result, conflict, releases, target)}")
            conflicts += len(result.migration.conflicts)
            if result.migration.conflicts and _reads_with(
                result.text, target, releases
            ):
                click.echo(
                    f"  {result.shown}: it also reads with {name} {target}; if it is "
                    f"already written with it, run again with --from {target}"
                )
            if result.changed:
                click.echo(
                    f"  {result.shown}: {result.migration.words_changed} word(s) change"
                )
    problems = sum(len(r.problems) for r in results)
    changed = [r for r in results if r.changed]
    if conflicts or problems:
        click.echo(
            f"{prefix}{conflicts} conflict(s), {problems} other problem(s); nothing "
            "written. Fix the lines above, then run the command again."
        )
        sys.exit(1)

    record = (
        f"set pack_versions.{language} to {target} in {display_path(config_path)}"
        if config_path is not None
        else "no .legesher/config.yml records the release"
    )
    if not write:
        click.echo(
            f"{prefix}no conflicts. Dry run: nothing written. Run again with --write "
            f"to write {len(changed)} file(s) and {record}."
        )
        return

    def finish() -> None:
        if config_path is not None:
            set_pack_version(config_path, language, target)

    try:
        _write_all(results, finish)
    except (OSError, ValueError) as exc:
        click.echo(
            f"{prefix}could not write ({exc}); every file and the project's entry "
            "are as they were",
            err=True,
        )
        sys.exit(1)
    click.echo(f"{prefix}wrote {len(changed)} file(s); {record}.")


__all__ = ["migrate"]
