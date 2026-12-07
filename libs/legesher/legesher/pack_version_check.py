"""Whether the installed language packs are the releases a project names.

A project names the release of each language pack its code is written in, as
``pack_versions`` in ``.legesher/config.yml`` (CORE-1893). A file stored with
one release's words does not read back with another's: with the Swedish word
for ``in`` changed, ``för x i omfattning(3):`` no longer compiles. So the
commands that read a project's code compare the named release with the one
installed, and the versions must match:

- ``legesher run``, ``legesher translate`` and ``legesher guard`` refuse,
  naming both releases and the ``legesher migrate`` line that moves the
  project to the installed one;
- the git clean filter only warns, so ``git add`` never fails inside git.

A language the project names no release for, and English, are never
compared, so a project with no entry behaves as it always has.

The comparison is switched off (``MISMATCH_CHECK_ENABLED``) until ``legesher
migrate`` exists: refusing a project that has no way to move would strand it.
The two are switched on together.
"""

from __future__ import annotations

import os
import shlex
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from legesher_i18n import CANONICAL_LANGUAGE, LanguagePackLoader
from legesher_i18n.language_registry import get_language_name

if TYPE_CHECKING:
    from legesher.config import LegesherConfig

#: Off until ``legesher migrate`` exists; then on, and every command below
#: compares. While off, nothing is read or compared, so a release in between
#: changes nothing for a user.
MISMATCH_CHECK_ENABLED = False


@dataclass(frozen=True)
class PackVersionMismatch:
    """A language whose installed pack is not the release the project names.

    Attributes:
        language: The language code (``sv``).
        named: The release the project's ``pack_versions`` names.
        installed: The release of the pack the loader serves, or None when
            that pack states none.
    """

    language: str
    named: str
    installed: str | None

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
    """The ``languages`` whose installed pack differs from ``pack_versions``.

    Each language once, in the order given. English, and a language with no
    entry, are never compared. A language with an entry and no pack at all
    is left to the command, which reports the missing pack itself.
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
        if installed != named:
            found.append(PackVersionMismatch(language, named, installed))
    return found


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
        installed = f"the installed {name} pack is {mismatch.installed}{older}"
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


def _source(config_path: Path | None, source: str | None) -> str:
    if source is not None:
        return source
    return str(config_path) if config_path else ".legesher/config.yml"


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
        lines.append(f"{prefix}{_difference(mismatch, where)}.")
        lines.append(f"{prefix}{outcome}; {_remedy(mismatch, config_path, cwd)}")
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
    "warning_lines",
]
