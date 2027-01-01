"""The markdown review template's hidden metadata line and the review-pin check.

A review template (the generated ``REFERENCE.md`` of one pack) opens with one
HTML comment that pins what the reviewer saw::

    <!-- legesher-review-template format=2 pack=legesher-i18n-python-si
         pack_version=0.0.3 python=3.14 code=si bcp47=si digest=0123456789ab -->

``format`` names the shape of the term tables and what a row means. The
generator writes :data:`FORMAT_VERSION`; the reader accepts every format in
:data:`READ_FORMATS`, so a review copied from an older template still reads
against that template (``review_parser`` documents each format's rows).

Three callers share this module so the line has one definition:

* ``scripts/generate_reference_docs.py`` stamps the line
  (:func:`render_metadata_line`);
* the future markdown parser reads it back (:func:`parse_metadata_line`) and
  turns it into the bundle's ``kit_version`` (:attr:`TemplateMetadata.kit_version`)
  and ``locale`` (the ``bcp47`` field);
* the pull-request check on a review file refuses a pin that names a pack
  version, Python version or locale that does not exist
  (:func:`check_review_pin`).

The check is pure: the caller supplies the sets of known versions. In the
monorepo :func:`known_pack_versions` derives them from a pack directory
(``pyproject.toml`` plus the stamped ``CHANGELOG.md`` headings); a check that
runs where no pack tree exists supplies them from whatever index it has.

File placement follows the registry's BCP 47 tag (:func:`review_folder`,
:func:`review_file_name`). A format 2 review is
``reviews/<bcp47>/<bcp47>-v<pack-version>-<github-username>.md``, the version
being the template's ``pack_version`` pin. A format 1 review keeps its two
names: ``<bcp47>-<github-username>.md`` for the first review of a pack version
and ``<bcp47>-<github-username>-<pack-version>.md`` after a version bump.
"""

from __future__ import annotations

import re
import subprocess
import unicodedata
from collections import Counter
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from pathlib import Path

from legesher_i18n.script_policy import BIDI_CONTROLS
from legesher_i18n.term_definitions import VERSION_ADDITIONS

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10
    import tomli as tomllib  # type: ignore[import-not-found, no-redef]

#: Bumped only on a deliberate change to the template's shape. Every template
#: regenerates on a bump; nothing else touches more than one pack's template.
#: Format 2 (CORE-3137) adds the Response column and asks for an answer on
#: every row.
FORMAT_VERSION = 2

#: The formats a review file may carry. Format 1 stays readable for the
#: reviews copied from a format 1 template before the bump.
READ_FORMATS = (1, 2)

METADATA_PREFIX = "legesher-review-template"

#: The longest line a review file may hold. The longest template line is about
#: a twentieth of this. A review file is read in a pull-request check before
#: anyone has looked at it, so the bound keeps the time one line can take small.
MAX_LINE = 5000

_FIELDS = ("format", "pack", "pack_version", "python", "code", "bcp47", "digest")
# Each pattern can read a line one way only, so the time to read a line grows
# with its length and no faster. The line is a contributor's.
_LINE_RE = re.compile(rf"^<!--\s*{re.escape(METADATA_PREFIX)}\s(?P<body>.*)-->\s*$")
# Never started inside a name, so a long run with no ``=`` is read once.
_PAIR_RE = re.compile(r"(?<![a-z_0-9])(?P<key>[a-z_0-9]+)=(?P<value>\S+)")
_CHANGELOG_VERSION_RE = re.compile(r"^## \[(?P<version>\d+\.\d+\.\d+)\]", re.MULTILINE)
#: What ends a line on GitHub's page: ``\r\n``, a lone ``\r``, or ``\n``.
_LINE_END_RE = re.compile(r"\r\n|\r|\n")
#: How much of a first line that is not a metadata line a message repeats. A
#: metadata line is about half of this.
_LINE_ECHO = 300


def split_lines(text: str) -> list[str]:
    """The lines of *text* as GitHub draws them, without a byte order mark.

    The one place that says what a line is. A review file is read from the
    working tree by the check and from a commit by the import, and both must
    read the same rows: a file whose lines end another way (``\r\n``, or a
    lone ``\r``) is the same file to both, and to the page a maintainer
    reads before the merge.
    """
    return _LINE_END_RE.split(text.lstrip("\ufeff"))


def first_line(text: str) -> str:
    """The first line of *text* (:func:`split_lines`), without reading the rest."""
    return _LINE_END_RE.split(text.lstrip("\ufeff"), maxsplit=1)[0]


def _acts(char: str) -> bool:
    """Whether a terminal or a log would act on *char* instead of showing it."""
    return (
        unicodedata.category(char) == "Cc" and char not in "\n\t"
    ) or char in BIDI_CONTROLS


def printable(text: str) -> str:
    """*text* with every control and hidden direction character as ``U+XXXX``.

    A report quotes the review file and is printed to a terminal and a CI log,
    where a raw escape sequence would act and a direction character would
    reorder the line. Line breaks and tabs stay, and so does every other
    character, a joiner inside a word included.
    """
    if not any(_acts(char) for char in text):
        return text
    return "".join(f"U+{ord(char):04X}" if _acts(char) else char for char in text)


def code_span(value: str) -> str:
    """*value* as one inert markdown code span, whatever it contains.

    Reviewer text reaches reports that may be posted on a pull request. Inside a
    code span GitHub renders no image, link or @-mention, so every value a
    reviewer controls goes through here: the fence is one backtick longer than
    the longest run inside, line breaks become spaces, and a control or hidden
    direction character is written as its code point (:func:`printable`).
    """
    flat = printable(" ".join(value.splitlines()))
    runs = [len(run) for run in re.findall(r"`+", flat)]
    fence = "`" * (max(runs, default=0) + 1)
    pad = " " if flat.startswith("`") or flat.endswith("`") or not flat else ""
    return f"{fence}{pad}{flat}{pad}{fence}"


class ReviewTemplateError(ValueError):
    """A template or review file whose metadata line cannot be trusted."""


@dataclass(frozen=True)
class TemplateMetadata:
    """The values stamped on a template's first line."""

    format: int
    pack: str
    pack_version: str
    python: str
    code: str
    bcp47: str
    digest: str

    @property
    def kit_version(self) -> str:
        """The bundle's ``kit_version`` for a review made from this template.

        Format 1 keeps the value it always had, so a re-import of a format 1
        file mints the same session. Later formats name themselves, because
        one pack version and digest then has two templates whose rows mean
        different things.
        """
        prefix = (
            "reference-md" if self.format == 1 else f"reference-md/format-{self.format}"
        )
        return f"{prefix}/{self.pack}@{self.pack_version}+py{self.python}#{self.digest}"


def render_metadata_line(meta: TemplateMetadata) -> str:
    """The HTML comment that opens a template, without a trailing newline."""
    pairs = " ".join(f"{name}={getattr(meta, name)}" for name in _FIELDS)
    return f"<!-- {METADATA_PREFIX} {pairs} -->"


def parse_metadata_line(text: str) -> TemplateMetadata:
    """Read the metadata line from the first line of *text*.

    Raises:
        ReviewTemplateError: when the first line is not a metadata line, a
            field is missing, or the format version is one this code does not
            read. The message names the offender.
    """
    line = first_line(text)
    if len(line) > MAX_LINE:
        raise ReviewTemplateError(
            f"the first line is longer than {MAX_LINE} characters, so it is not a "
            f"{METADATA_PREFIX} metadata line"
        )
    match = _LINE_RE.match(line)
    shown = code_span(line if len(line) <= _LINE_ECHO else line[:_LINE_ECHO] + "...")
    if match is None:
        raise ReviewTemplateError(
            f"the first line is not a {METADATA_PREFIX} metadata line: {shown}"
        )
    pairs = [
        (m.group("key"), m.group("value"))
        for m in _PAIR_RE.finditer(match.group("body"))
    ]
    counts = Counter(key for key, _ in pairs)
    duplicated = sorted(key for key, count in counts.items() if count > 1)
    if duplicated:
        raise ReviewTemplateError(
            f"metadata line repeats {', '.join(duplicated)}: {shown}"
        )
    values = dict(pairs)
    missing = [name for name in _FIELDS if name not in values]
    if missing:
        raise ReviewTemplateError(
            f"metadata line is missing {', '.join(missing)}: {shown}"
        )
    readable = {str(version): version for version in READ_FORMATS}
    if values["format"] not in readable:
        raise ReviewTemplateError(
            f"metadata line says format={code_span(values['format'])}; this code reads "
            + " and ".join(f"format={version}" for version in READ_FORMATS)
        )
    return TemplateMetadata(
        format=readable[values["format"]],
        pack=values["pack"],
        pack_version=values["pack_version"],
        python=values["python"],
        code=values["code"],
        bcp47=values["bcp47"],
        digest=values["digest"],
    )


def known_python_versions(pack_root: Path) -> set[str]:
    """The Python versions a review of this pack may pin.

    Each version file the pack has, plus every release the term inventory
    registers after the newest file: the loader serves that release the
    newest file, and the template is rendered at the newest registered
    release whether or not the pack has a file for it yet.
    """
    files = {
        path.stem for path in pack_root.glob("legesher_i18n_python_*/packs/3.*.yml")
    }
    if not files:
        return files
    newest = max(files, key=_minor)
    return files | {
        release for release in VERSION_ADDITIONS if _minor(release) > _minor(newest)
    }


def _minor(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split(".")[:2])


_PYPROJECT_VERSION_RE = re.compile(
    r'^\+version = "(?P<version>\d+\.\d+\.\d+)"', re.MULTILINE
)


def known_pack_versions(pack_root: Path, *, use_git: bool = True) -> set[str]:
    """Every version a pack has carried.

    Three sources, unioned: the current ``pyproject.toml``; the stamped
    ``CHANGELOG.md`` headings (``## [0.0.2] - 2026-04-29``); and, when
    *use_git* is true and the pack sits in a git checkout, every ``version =``
    line ever added to its ``pyproject.toml``. The git source matters because
    the changelog stamp is not tied to the bump: a pack can sit at 0.0.3 with
    only 0.0.2 and 0.0.1 stamped. No release tag exists yet for any pack.
    """
    versions: set[str] = set()
    pyproject = pack_root / "pyproject.toml"
    if pyproject.is_file():
        with pyproject.open("rb") as handle:
            data = tomllib.load(handle)
        version = data.get("project", {}).get("version")
        if isinstance(version, str):
            versions.add(version)
    changelog = pack_root / "CHANGELOG.md"
    if changelog.is_file():
        versions.update(
            m.group("version")
            for m in _CHANGELOG_VERSION_RE.finditer(
                changelog.read_text(encoding="utf-8")
            )
        )
    if use_git and pyproject.is_file():
        versions.update(_versions_from_git(pyproject))
    return versions


def _versions_from_git(pyproject: Path) -> set[str]:
    """``version =`` values ever added to *pyproject* per git; empty outside a checkout."""
    try:
        result = subprocess.run(
            [
                "git",
                "-C",
                str(pyproject.parent),
                "log",
                "--format=",
                "-p",
                "--",
                pyproject.name,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    if result.returncode != 0:
        return set()
    return {m.group("version") for m in _PYPROJECT_VERSION_RE.finditer(result.stdout)}


def known_pins_from_template(
    template: Path, *, use_git: bool = True
) -> tuple[set[str], set[str]]:
    """``(pack versions, Python versions)`` a published template has ever pinned.

    The index a check uses where no pack tree exists (in-your-language, which
    holds only ``reference/<tag>.md``): the template's own metadata line, plus,
    when *use_git* is true, every metadata line git history ever added to it.
    A review pinning a version that no published template carried is refused.
    """
    versions: set[str] = set()
    pythons: set[str] = set()
    lines = [first_line(template.read_text(encoding="utf-8"))]
    if use_git:
        try:
            result = subprocess.run(
                [
                    "git",
                    "-C",
                    str(template.parent),
                    "log",
                    "--format=",
                    "-p",
                    "--",
                    template.name,
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=60,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            result = None
        if result is not None and result.returncode == 0:
            lines += [
                line[1:]
                for line in result.stdout.splitlines()
                if line.startswith("+<!--")
            ]
    for line in lines:
        try:
            meta = parse_metadata_line(line)
        except ReviewTemplateError:
            continue
        versions.add(meta.pack_version)
        pythons.add(meta.python)
    return versions, pythons


def templates_at(repo: Path, ref: str, path: str) -> list[str]:
    """Every version of the template at *path* reachable from *ref*, newest first.

    The trusted source for a pull-request check: read from the BASE ref, never
    from the pull request's own checkout, so a pull request that also edits
    ``reference/<tag>.md`` cannot vouch for its own review. The full list lets a
    review pinned before a version bump be read against the template it was
    copied from (match it by the metadata line).

    *path* is taken literally (``--literal-pathspecs``): it is built from a
    review's own metadata, so a ``?`` or ``*`` in it must never glob.

    Raises:
        ReviewTemplateError: when git cannot read *path* at *ref*, *ref* is not a
            ref, or a version is not UTF-8.
    """
    if not ref or ref.startswith("-"):
        raise ReviewTemplateError(f"{code_span(ref)} is not a git ref")

    def git(*args: str) -> bytes:
        try:
            result = subprocess.run(
                ["git", "--literal-pathspecs", "-C", str(repo), *args],
                capture_output=True,
                timeout=60,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as error:
            raise ReviewTemplateError(
                f"git could not run in {repo}: {error}"
            ) from error
        if result.returncode != 0:
            raise ReviewTemplateError(
                f"git {' '.join(args[:2])} failed in {repo}: "
                f"{result.stderr.decode('utf-8', 'replace').strip()}"
            )
        return result.stdout

    commits = git("log", "--format=%H", ref, "--", path).decode("ascii").split()
    if not commits:
        raise ReviewTemplateError(
            f"{code_span(path)} has no history at {code_span(ref)}"
        )
    texts: list[str] = []
    for commit in commits:
        try:
            texts.append(git("show", f"{commit}:{path}").decode("utf-8"))
        except UnicodeDecodeError as error:
            raise ReviewTemplateError(
                f"{code_span(path)} at {commit} is not UTF-8: {error}"
            ) from error
    return texts


def check_review_pin(
    meta: TemplateMetadata,
    *,
    known_versions: Collection[str],
    python_versions: Collection[str],
    registry_entry: Mapping[str, object] | None,
) -> list[str]:
    """Problems with a review's pin, empty when the pin names things that exist.

    Args:
        meta: the parsed metadata line of the review file.
        known_versions: every pack version that has existed for ``meta.pack``.
        python_versions: the Python versions the pack's template may pin
            (:func:`known_python_versions`, or the pins its history carries).
        registry_entry: the registry entry for ``meta.code``, or ``None`` when
            the registry has no such language.
    """
    problems: list[str] = []
    if meta.pack_version not in known_versions:
        problems.append(
            f"{code_span(meta.pack)} has no version {code_span(meta.pack_version)} "
            f"(known: {', '.join(sorted(known_versions)) or 'none'})"
        )
    if meta.python not in python_versions:
        problems.append(
            f"{code_span(meta.pack)} has no review template for Python "
            f"{code_span(meta.python)} (its templates pin: "
            f"{', '.join(sorted(python_versions)) or 'none'})"
        )
    if registry_entry is None:
        problems.append(f"code {code_span(meta.code)} is not in the language registry")
    elif registry_entry.get("bcp47") != meta.bcp47:
        problems.append(
            f"bcp47 {code_span(meta.bcp47)} disagrees with the registry's "
            f"{registry_entry.get('bcp47')} for code {code_span(meta.code)}"
        )
    return problems


def review_folder(code: str, bcp47: str) -> str:
    """The ``reviews/<folder>`` name for a language: its BCP 47 tag.

    The bundle's ``locale`` is BCP 47 and a dialect pack's tag (``es-MX``) is
    already a folder name, so the folder is the tag, never the pack ``code``.
    ``code`` is accepted so a caller holding both never has to pick.
    """
    del code
    return bcp47


#: What comes before the pack version in a format 2 file name (``am-v0.0.3-<user>.md``).
#: The one place to change it; the check and the generated templates read it.
REVIEW_FILE_VERSION_PREFIX = "v"


def review_file_name(
    folder: str,
    github_username: str,
    pack_version: str | None = None,
    *,
    format: int = FORMAT_VERSION,
) -> str:
    """The file name of one review, in ``reviews/<folder>/``.

    Format 2 and later: ``<folder>-v<pack_version>-<username>.md``, the version
    being the template's ``pack_version`` pin, so it is required. Format 1:
    ``<folder>-<username>.md``, or ``<folder>-<username>-<pack_version>.md`` after
    a bump.
    """
    if format >= 2:
        if pack_version is None:
            raise ValueError("a format 2 review file name carries the pack version")
        return (
            f"{folder}-{REVIEW_FILE_VERSION_PREFIX}{pack_version}-{github_username}.md"
        )
    if pack_version is None:
        return f"{folder}-{github_username}.md"
    return f"{folder}-{github_username}-{pack_version}.md"
