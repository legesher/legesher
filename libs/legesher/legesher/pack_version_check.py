"""Whether the installed language packs read a project's code with its words.

A project names the release of each language pack its code is written in, as
``pack_versions`` in ``.legesher/config.yml`` (CORE-1893). A file stored with
one release's words does not read back with another's: with the Swedish word
for ``in`` changed, ``för x i omfattning(3):`` no longer compiles. So the
commands that read a project's code compare the named release with the one
installed. What matters is the words, not the number: a release that changed
no word (a note, a message, the file format) reads the code the same way.

- When the installed word history shows the two releases' words differ,
  ``legesher run``, ``legesher translate`` and ``legesher guard`` refuse,
  naming both releases and the ``legesher migrate`` line that moves the
  project to the installed one; the git clean filter warns, so ``git add``
  never fails inside git.
- When it shows they are the same, nothing is said.
- When the installed packs carry no word history for the project's release,
  whether a word changed cannot be told: the commands warn and carry on.

A language the project names no release for, and English, are never
compared, so a project with no entry behaves as it always has.
"""

from __future__ import annotations

import os
import shlex
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from legesher_i18n import CANONICAL_LANGUAGE, LanguagePackLoader
from legesher_i18n.language_registry import get_language_name
from legesher_i18n.exceptions import LanguagePackError
from legesher_i18n.word_history import (
    WORD_SECTIONS,
    WordHistoryError,
    installed_words,
    load_history,
)

if TYPE_CHECKING:
    from legesher.config import LegesherConfig

#: On since ``legesher migrate`` exists, which moves a refused project. While
#: off, nothing is read or compared.
MISMATCH_CHECK_ENABLED = True


@dataclass(frozen=True)
class PackVersionMismatch:
    """A language whose installed pack is not the release the project names.

    Attributes:
        language: The language code (``sv``).
        named: The release the project's ``pack_versions`` names.
        installed: The release of the pack the loader serves, or None when
            that pack states none.
        words_differ: True when the installed word history shows the two
            releases' words differ, the case the commands refuse; None when
            it cannot tell (no history for one of them).
        history_problem: Why the installed word history could not be used,
            when it is there and cannot be.
    """

    language: str
    named: str
    installed: str | None
    words_differ: bool | None = None
    history_problem: str | None = None

    @property
    def installed_is_older(self) -> bool:
        """Whether the installed release is older than the one named."""
        if self.installed is None:
            return False
        return _release_key(self.installed) < _release_key(self.named)


def _release_key(release: str) -> tuple[int, ...]:
    return tuple(int(part) for part in release.split("."))


def installed_pack_versions(
    languages: Iterable[str], loader: LanguagePackLoader | None = None
) -> dict[str, str]:
    """The release of each language's installed pack, as ``pack_versions``.

    What ``legesher init`` records. In the order given, each language once.
    English is Python's own words and has no entry, and neither has a
    language with no pack or a pack that states no release.
    """
    loader = loader or LanguagePackLoader()
    versions: dict[str, str] = {}
    for language in languages:
        if language == CANONICAL_LANGUAGE or language in versions:
            continue
        release = loader.pack_version(language)
        if release is not None:
            versions[language] = release
    return versions


def mismatches(
    pack_versions: Mapping[str, str],
    languages: Iterable[str],
    loader: LanguagePackLoader | None = None,
) -> list[PackVersionMismatch]:
    """The ``languages`` whose installed pack may not read the project's words.

    Each language once, in the order given. English, and a language with no
    entry, are never compared. A language with an entry and no pack at all
    is left to the command, which reports the missing pack itself. A release
    the installed word history shows has the installed release's words is
    not a mismatch.
    """
    loader = loader or LanguagePackLoader()
    found: list[PackVersionMismatch] = []
    seen: set[str] = set()
    for language in languages:
        if language in seen or language == CANONICAL_LANGUAGE:
            continue
        seen.add(language)
        named = pack_versions.get(language)
        if named is None:
            continue
        if not loader.has_pack(language):
            continue
        installed = loader.pack_version(language)
        if installed == named:
            continue
        same, problem = _same_words(language, named, installed)
        if same is True:
            continue
        found.append(
            PackVersionMismatch(
                language,
                named,
                installed,
                None if same is None else True,
                history_problem=problem,
            )
        )
    return found


def _same_words(
    language: str, named: str, installed: str | None
) -> tuple[bool | None, str | None]:
    """``(same, problem)``: whether the installed word history shows two
    releases share their words, None when it cannot tell, and why not when
    the history is there and cannot be used.

    The history is trusted for the installed release only where it holds
    the installed pack's own words for this Python, so a history from
    another installation cannot vouch for words that were not loaded.
    """
    if installed is None:
        return None, None
    try:
        history = load_history(language)
    except WordHistoryError as exc:
        return None, str(exc)
    if history is None:
        return None, None
    same = history.same_words(named, installed)
    if same is None:
        return None, None
    running = f"{sys.version_info.major}.{sys.version_info.minor}"
    try:
        recorded = history.words(installed, running)
        loaded = installed_words(language, running)
    except (WordHistoryError, LanguagePackError) as exc:
        return None, str(exc)
    if any(
        getattr(recorded, section) != getattr(loaded, section)
        for section in WORD_SECTIONS
    ):
        return None, (
            f"its words for {installed} are not the installed pack's; reinstall "
            "Legesher's language packs"
        )
    return same, None


def project_mismatches(
    languages: Iterable[str],
    config: LegesherConfig | None = None,
    repo_root: Path | None = None,
) -> tuple[list[PackVersionMismatch], Path | None]:
    """The mismatches for the project's own config, and that config's path.

    ``([], None)`` while the check is switched off, without reading any
    file. ``config`` is the loaded configuration when the command already
    has one; otherwise it is loaded (from ``repo_root`` when given).
    """
    if not MISMATCH_CHECK_ENABLED:
        return [], None
    if config is None:
        from legesher.config import LegesherConfig

        config = LegesherConfig.load(repo_root)
    if not config.pack_versions:
        return [], config.project_source
    return mismatches(config.pack_versions, languages), config.project_source


def migrate_command(
    mismatch: PackVersionMismatch,
    config_path: Path | None,
    cwd: Path | None = None,
) -> str:
    """The ``legesher migrate`` line that moves the project to the installed
    release, for the project whose config is ``config_path``.

    The project is the directory that holds ``.legesher/``, named from
    ``cwd`` without following links (a linked ``.legesher`` still belongs to
    the project it sits in), with ``/`` between parts on every platform and
    quoted for a POSIX shell.
    """
    target = "."
    if config_path is not None:
        root = Path(os.path.abspath(config_path)).parent.parent
        here = Path(os.path.abspath(cwd or Path.cwd()))
        try:
            target = Path(os.path.relpath(root, here)).as_posix()
        except ValueError:  # another drive on Windows
            target = root.as_posix()
        if target.startswith("-"):  # never read as an option
            target = f"./{target}"
    return (
        f"legesher migrate {shlex.quote(target)} --lang "
        f"{shlex.quote(mismatch.language)} --to {mismatch.installed}"
    )


def _difference(mismatch: PackVersionMismatch, where: str) -> str:
    name = get_language_name(mismatch.language)
    if mismatch.installed is None:
        installed = f"the installed {name} pack states no release number"
    else:
        older = ", which is older" if mismatch.installed_is_older else ""
        differ = " with other words" if mismatch.words_differ else ""
        installed = f"the installed {name} pack is {mismatch.installed}{older}{differ}"
    return (
        f"this project's code is written with the {name} pack {mismatch.named} "
        f"(pack_versions in {where}), but {installed}"
    )


def _remedy(
    mismatch: PackVersionMismatch, config_path: Path | None, cwd: Path | None
) -> str:
    name = get_language_name(mismatch.language)
    if mismatch.installed is None:
        return "reinstall Legesher's language packs, then run the command again"
    if mismatch.installed_is_older:
        return (
            f"upgrade Legesher's language packs to a release that has {name} "
            f"{mismatch.named}, then run the command again"
        )
    return f"move the project with: {migrate_command(mismatch, config_path, cwd)}"


def display_path(path: Path) -> str:
    """``path`` relative to the working directory when it is under it."""
    try:
        relative = os.path.relpath(path)
    except ValueError:  # another drive on Windows
        return str(path)
    return str(path) if relative.startswith("..") else relative


def _source(config_path: Path | None, source: str | None) -> str:
    if source is not None:
        return source
    return display_path(config_path) if config_path else ".legesher/config.yml"


def refusal_lines(
    found: list[PackVersionMismatch],
    config_path: Path | None,
    *,
    prefix: str,
    outcome: str,
    cwd: Path | None = None,
    source: str | None = None,
) -> list[str]:
    """What a command that refuses prints, one difference and remedy each.

    ``outcome`` says what did not happen (``nothing was run``). ``source``
    names where the release was read when that is not the file on disk
    (``guard --diff`` reads the one ``HEAD`` holds).
    """
    where = _source(config_path, source)
    lines: list[str] = []
    for mismatch in found:
        if mismatch.words_differ is not True:
            continue
        lines.append(f"{prefix}{_difference(mismatch, where)}.")
        lines.append(f"{prefix}{outcome}; {_remedy(mismatch, config_path, cwd)}")
    return lines


def refuses(found: list[PackVersionMismatch]) -> bool:
    """Whether a command refuses: some release's words differ."""
    return any(mismatch.words_differ is True for mismatch in found)


def uncertain_lines(
    found: list[PackVersionMismatch],
    config_path: Path | None,
    *,
    prefix: str,
    source: str | None = None,
) -> list[str]:
    """The warning a command prints, and carries on, for each release whose
    words the installed packs cannot compare."""
    where = _source(config_path, source)
    lines: list[str] = []
    for mismatch in found:
        if mismatch.words_differ is not None:
            continue
        name = get_language_name(mismatch.language)
        lines.append(f"{prefix}warning: {_difference(mismatch, where)}.")
        if mismatch.history_problem is not None:
            lines.append(
                f"{prefix}the installed word history cannot be used "
                f"({mismatch.history_problem}), so the code is read with the "
                "installed words"
            )
        elif mismatch.installed is None or mismatch.installed_is_older:
            lines.append(
                f"{prefix}the installed language packs carry no word history for "
                f"{name} {mismatch.named}, so the code is read with the installed "
                f"words; {_remedy(mismatch, config_path, None)}"
            )
        else:
            lines.append(
                f"{prefix}the installed language packs carry no word history for "
                f"{name} {mismatch.named}, so the code is read with the installed "
                "words. If it reads as it should, record the installed release "
                f"with: legesher config set pack_versions.{mismatch.language} "
                f"{mismatch.installed}"
            )
    return lines


def warning_lines(
    found: list[PackVersionMismatch],
    config_path: Path | None,
    *,
    prefix: str,
    cwd: Path | None = None,
) -> list[str]:
    """What the git filter prints: the same facts, as a warning."""
    where = _source(config_path, None)
    lines: list[str] = []
    for mismatch in found:
        if mismatch.words_differ is not True:
            continue
        lines.append(f"{prefix}warning: {_difference(mismatch, where)}.")
        lines.append(
            f"{prefix}the file was filtered with the installed words; "
            f"{_remedy(mismatch, config_path, cwd)}"
        )
    return lines


__all__ = [
    "MISMATCH_CHECK_ENABLED",
    "PackVersionMismatch",
    "installed_pack_versions",
    "migrate_command",
    "mismatches",
    "project_mismatches",
    "refusal_lines",
    "refuses",
    "uncertain_lines",
    "warning_lines",
]
