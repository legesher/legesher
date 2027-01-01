#!/usr/bin/env python3
"""Write each foundation package's floor on its foundation siblings (CORE-3121).

``legesher-core``, ``legesher-i18n`` and ``legesher`` share one version and
release together. A package that starts using a sibling's new API cannot name
the release that will carry it: that version does not exist until the release
commit is cut. ``legesher`` 0.29.0 shipped accepting ``legesher-core`` 0.28.3
that way, and its CLI could not start (CORE-3119).

So the release writes the floors. The foundation train runs this script as
semantic-release's ``build_command``: after semantic-release has written the
new version into every ``version_toml`` file, and before it commits. Each
requirement one foundation package places on another gets ``>=<that version>``
in place of its old floor, and the edit lands in the release commit with the
version it names. If anything here fails, semantic-release stops before it
commits or tags.

What it touches, and nothing else:

* the packages are the ``version_toml`` entries of the root
  ``[tool.semantic_release]``, less the root workspace package, which is never
  published;
* in each, only requirements on another of those packages, in ``dependencies``
  and ``optional-dependencies``;
* in each such requirement, only the ``>=`` clause. Extras, the upper bound, a
  marker, every comment and every other byte of the file stay as they were.

A requirement on a package with its own version line (``legesher-runtime``,
``legesher-packs``) is left alone. A floor on ``legesher-runtime`` is raised by
hand, and ``scripts/tests/test_internal_dependency_floors.py`` checks it;
``legesher-i18n``'s range on ``legesher-packs`` follows that package's minor
line, and ``scripts/tests/test_i18n_requires_packs.py`` checks it.

Usage:
    uv run python scripts/write_foundation_sibling_floors.py            # write
    uv run python scripts/write_foundation_sibling_floors.py --check    # exit 1 if any floor differs

``--check`` also exits 1, with the same ``error:`` line a release would stop
on, for a requirement the script could not rewrite at the next release.

``NEW_VERSION``, which semantic-release sets for its build command, must equal
the version found in the files when it is set.
"""

from __future__ import annotations

import argparse
import copy
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name
from packaging.version import InvalidVersion, Version

ROOT = Path(__file__).resolve().parent.parent
VERSION_KEY = "project.version"


class FloorError(Exception):
    """The floors cannot be written safely; nothing has been changed."""


@dataclass(frozen=True)
class Floor:
    """One requirement a foundation package places on a foundation sibling."""

    path: Path
    old: str
    new: str

    @property
    def stale(self) -> bool:
        return self.old != self.new


def _load(path: Path) -> tuple[str, dict]:
    try:
        text = path.read_bytes().decode("utf-8")
        return text, tomllib.loads(text)
    except FileNotFoundError:
        raise FloorError(f"{path}: no such file") from None
    except UnicodeDecodeError as error:
        raise FloorError(f"{path}: not UTF-8: {error}") from None
    except tomllib.TOMLDecodeError as error:
        raise FloorError(f"{path}: not valid TOML: {error}") from None


def foundation_pyprojects(root: Path = ROOT) -> list[Path]:
    """The ``pyproject.toml`` of every published package the foundation train versions."""
    _, document = _load(root / "pyproject.toml")
    entries = document.get("tool", {}).get("semantic_release", {}).get("version_toml")
    if not entries:
        raise FloorError("pyproject.toml: [tool.semantic_release] has no version_toml")
    paths = []
    for entry in entries:
        file, _, key = entry.partition(":")
        if key != VERSION_KEY:
            raise FloorError(
                f"pyproject.toml: version_toml entry {entry!r} is not a {VERSION_KEY}"
            )
        # The root workspace package holds the config and is never published.
        if Path(file) != Path("pyproject.toml"):
            paths.append(root / file)
    if len(paths) < 2:
        raise FloorError("pyproject.toml: version_toml names fewer than two packages")
    return paths


def _with_floor(requirement: str, version: Version, where: str) -> str:
    """``requirement`` with its one ``>=`` clause naming ``version``."""
    try:
        parsed = Requirement(requirement)
    except InvalidRequirement as error:
        raise FloorError(
            f"{where}: {requirement!r} is not a requirement: {error}"
        ) from None
    floors = [clause for clause in parsed.specifier if clause.operator == ">="]
    if len(floors) != 1:
        raise FloorError(
            f"{where}: {requirement!r} needs exactly one '>=' clause to hold the floor, "
            f"and has {len(floors)}"
        )
    head, marker_sep, marker = requirement.partition(";")
    pattern = re.compile(
        r">=\s*" + re.escape(floors[0].version) + r"(?![0-9A-Za-z.+!*-])"
    )
    rewritten, count = pattern.subn(f">={version}", head)
    if count != 1:
        raise FloorError(
            f"{where}: cannot find the floor of {requirement!r} to rewrite"
        )
    rewritten += marker_sep + marker
    try:
        result = Requirement(rewritten)
    except InvalidRequirement as error:
        raise FloorError(
            f"{where}: {rewritten!r} is not a requirement: {error}"
        ) from None
    expected = {str(c) for c in parsed.specifier if c.operator != ">="} | {
        f">={version}"
    }
    if (
        result.name != parsed.name
        or result.extras != parsed.extras
        or str(result.marker) != str(parsed.marker)
        or result.url != parsed.url
        or {str(c) for c in result.specifier} != expected
    ):
        raise FloorError(f"{where}: rewriting {requirement!r} gave {rewritten!r}")
    if not result.specifier.contains(version, prereleases=True):
        raise FloorError(
            f"{where}: {rewritten!r} would refuse the version being released; "
            "widen its upper bound in a pull request first"
        )
    return rewritten


def _quoted(text: str, requirement: str, places: int, where: str) -> list[str]:
    """The TOML strings in ``text`` that hold ``requirement``, quotes included.

    There must be as many as the lists that require it, or the text cannot be
    edited without guessing: a comment or another key may quote the same
    string, or the requirement may be spelled with an escape.
    """
    found = {quote: text.count(f"{quote}{requirement}{quote}") for quote in ('"', "'")}
    if sum(found.values()) != places:
        raise FloorError(
            f"{where}: {requirement!r} is required in {places} place(s), and the file "
            f"holds that string {sum(found.values())} time(s), so it cannot be rewritten "
            "safely"
        )
    return [f"{quote}{requirement}{quote}" for quote, count in found.items() if count]


def _same_version(announced: str, version: Version) -> bool:
    """semantic-release spells a prerelease ``0.33.0-rc.1``; the files, read
    back, give ``0.33.0rc1``."""
    try:
        return Version(announced) == version
    except InvalidVersion:
        return False


def plan(root: Path = ROOT) -> tuple[Version, dict[Path, str], list[Floor]]:
    """The shared version, each file's new text, and every sibling floor found.

    Reads and checks everything; writes nothing.
    """
    loaded = {path: _load(path) for path in foundation_pyprojects(root)}
    names: dict[str, Path] = {}
    versions: dict[Path, str] = {}
    for path, (_, document) in loaded.items():
        project = document.get("project", {})
        if "name" not in project or "version" not in project:
            raise FloorError(
                f"{path.relative_to(root)}: [project] needs a name and a version"
            )
        names[canonicalize_name(project["name"])] = path
        versions[path] = project["version"]
    if len(set(versions.values())) != 1:
        shown = ", ".join(f"{p.relative_to(root)} {v}" for p, v in versions.items())
        raise FloorError(f"the foundation packages do not share one version: {shown}")
    try:
        version = Version(next(iter(versions.values())))
    except InvalidVersion as error:
        raise FloorError(str(error)) from None
    announced = os.environ.get("NEW_VERSION")
    if announced and not _same_version(announced, version):
        raise FloorError(
            f"NEW_VERSION is {announced} but the files hold {version}: "
            "run this after semantic-release has written the new version"
        )

    texts: dict[Path, str] = {}
    floors: list[Floor] = []
    for path, (text, document) in loaded.items():
        relative = str(path.relative_to(root))
        project = document["project"]
        own = canonicalize_name(project["name"])
        expected = copy.deepcopy(document)
        lists = [expected["project"].get("dependencies", [])]
        lists.extend(expected["project"].get("optional-dependencies", {}).values())
        # Each distinct sibling requirement, with every list slot that holds it.
        slots: dict[str, list[tuple[list, int]]] = {}
        for requirements in lists:
            for index, requirement in enumerate(requirements):
                try:
                    name = canonicalize_name(Requirement(requirement).name)
                except InvalidRequirement as error:
                    raise FloorError(f"{relative}: {requirement!r}: {error}") from None
                if name in names and name != own:
                    slots.setdefault(requirement, []).append((requirements, index))
        # Every requirement is found in the file as it is, stale or not, so
        # one the next release could not rewrite fails --check now.
        located = {
            requirement: _quoted(text, requirement, len(held), relative)
            for requirement, held in slots.items()
        }
        # The strings found must be the requirements themselves. With a
        # stand-in written over each, the file has to parse to the same
        # document with the stand-in in those list slots and nowhere else.
        trial = text
        for number, (requirement, held) in enumerate(slots.items()):
            stand_in = f"sibling-floor-{number}"
            for old in located[requirement]:
                trial = trial.replace(old, old[0] + stand_in + old[-1])
            for requirements, index in held:
                requirements[index] = stand_in
        proved = tomllib.loads(trial) == expected
        for requirement, held in slots.items():
            for requirements, index in held:
                requirements[index] = requirement
        if not proved:
            raise FloorError(
                f"{relative}: a string that holds a sibling requirement is not the "
                "requirement itself, so the floors cannot be rewritten safely"
            )

        for requirement, held in slots.items():
            rewritten = _with_floor(requirement, version, relative)
            floors.extend(Floor(path, requirement, rewritten) for _ in held)
            if rewritten != requirement:
                for old in located[requirement]:
                    text = text.replace(old, old[0] + rewritten + old[-1])
                for requirements, index in held:
                    requirements[index] = rewritten
        # The edit is made in the text, to keep comments and layout. Parsed
        # again, the file must differ from the original in those strings only.
        if tomllib.loads(text) != expected:
            raise FloorError(
                f"{relative}: the rewrite changed more than the sibling floors"
            )
        texts[path] = text
    return version, texts, floors


def stale_floors(root: Path = ROOT) -> list[Floor]:
    """Sibling floors that differ from the foundation's version."""
    return [floor for floor in plan(root)[2] if floor.stale]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--check", action="store_true", help="report, write nothing")
    parser.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    root = args.root.resolve()

    try:
        version, texts, floors = plan(root)
    except FloorError as error:
        # One line: a parser's message can run on to a drawing of the input.
        print(f"error: {str(error).splitlines()[0]}", file=sys.stderr)
        return 1
    if not floors:
        print(
            "error: no foundation package requires a foundation sibling",
            file=sys.stderr,
        )
        return 1

    stale = [floor for floor in floors if floor.stale]
    if args.check:
        for floor in stale:
            print(
                f"{floor.path.relative_to(root)}: {floor.old!r} should be {floor.new!r}"
            )
        if stale:
            print(
                f"\nThe foundation release writes these floors with its version ({version}). "
                "Do not edit them by hand. Restore them with: "
                "uv run python scripts/write_foundation_sibling_floors.py"
            )
            return 1
        print(f"All {len(floors)} foundation sibling floors name {version}.")
        return 0

    for path in {floor.path for floor in stale}:
        path.write_bytes(texts[path].encode("utf-8"))
    for floor in floors:
        state = (
            f"{floor.old} -> {floor.new}" if floor.stale else f"{floor.new} (unchanged)"
        )
        print(f"{floor.path.relative_to(root)}: {state}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
