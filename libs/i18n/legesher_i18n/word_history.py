"""The words of every release of a language pack (CORE-1893).

Code is stored in its author's language, with the words of the pack release
it was written in. To read it with another release's words, ``legesher
migrate`` needs both releases' words at once, offline and with no account.
The packs package carries them: one history file per pack, written at each
release, holding the words of every release of that pack so far.

What a history holds is what the localizer swaps: ``keywords``, ``builtins``,
``exceptions`` and ``implicit_params``, for every Python tier. Messages,
symbol names, notes and metadata are not words and are not kept.

The file, ``<root>/<target>/<language>.json``::

    {
      "format": 1,
      "target": "python",
      "language": "sv",
      "releases": {"0.0.5": "sha256:<hex>", "0.0.6": "sha256:<hex>"},
      "words": {
        "sha256:<hex>": {
          "3.10": {"keywords": {...}, "builtins": {...}, "exceptions": {...},
                   "implicit_params": {...}},
          "3.11": {"keywords": {"except*": "..."}}
        }
      }
    }

- ``releases`` maps each release number to the digest of its words. Two
  releases with the same words share one digest and one entry in ``words``,
  so "did the words change between these two releases" is a comparison of
  two strings.
- ``words`` holds each distinct set once, keyed by its digest. The oldest
  tier is written whole; every later tier holds only the terms it adds or
  spells differently, read as the loader merges tiers (a later tier's term
  replaces the earlier one's). A tier never drops a term.
- The digest is ``sha256:`` and the hex SHA-256 of the canonical JSON of the
  whole set, every tier written out in full (``words_digest``). A reader
  checks it, so a set that was edited after it was written is refused.

A release's words never change once written: adding a release that is
already in the history with other words is refused.

The history is read from the installed ``legesher-packs`` package
(``installed_history_root``). Nothing reads one from ``legesher-i18n``.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .exceptions import LanguagePackError, PackNotFoundError
from .pack_loader import (
    PACK_VERSION_PATTERN,
    LanguagePack,
    LanguagePackLoader,
    _parse_xy,
    _tier_versions,
    packs_root,
    read_pack_version,
)
from .schema_validator import LanguagePackMetadata, SchemaValidator

#: The format this module writes and reads.
HISTORY_FORMAT = 1

#: The sections the localizer swaps, in the order a file lists them.
WORD_SECTIONS = ("keywords", "builtins", "exceptions", "implicit_params")

#: The history's directory in the installed ``legesher-packs`` (``PACKS_PACKAGE``).
HISTORY_DIRNAME = "history"

#: A history file larger than this is refused unread.
MAX_HISTORY_BYTES = 4 * 1024 * 1024

#: The most tiers one word set may have, and terms one tier's section may
#: hold: far above any pack (5 tiers, about 200 terms), and low enough that a
#: crafted file cannot make a reader build a set it will only refuse.
MAX_TIERS = 64
MAX_TERMS = 1024

#: The most distinct word sets one history may hold.
MAX_WORD_SETS = 512

_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}\Z")
_TIER = re.compile(r"^[0-9]+\.[0-9]+\Z")

TierWords = dict[str, dict[str, str]]
"""One tier's words: section name to ``{English term: word}``."""

WordSet = dict[str, TierWords]
"""One release's words: tier (``3.13``) to that tier's words, every tier in full."""


class WordHistoryError(LanguagePackError):
    """A history file that cannot be used, or a release it cannot serve."""


def release_key(release: str) -> tuple[int, ...]:
    """A release number as a tuple that sorts the way releases do."""
    return tuple(int(part) for part in release.split("."))


def _tier_key(tier: str) -> tuple[int, int]:
    return _parse_xy(tier) or (0, 0)


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def words_digest(words: WordSet) -> str:
    """The digest of a word set: ``sha256:`` and the hex digest of its
    canonical JSON, every tier written out in full."""
    full = {
        tier: {section: dict(words[tier].get(section, {})) for section in WORD_SECTIONS}
        for tier in words
    }
    return "sha256:" + hashlib.sha256(_canonical(full).encode("utf-8")).hexdigest()


class _OneDirectoryLoader(LanguagePackLoader):
    """A loader that discovers one pack, in one directory."""

    def __init__(self, key: str, module_dir: Path) -> None:
        super().__init__()
        self._discovered_packs = {key: module_dir}

    def _discover_packs(self) -> dict[str, Path]:
        return dict(self._discovered_packs or {})


def words_of_pack(
    module_dir: Path, language: str, target: str = "python"
) -> tuple[str, WordSet]:
    """``(release, words)`` of the pack in ``module_dir``, as the loader
    serves it, every tier merged in full.

    Read through the loader, so the words are the ones the loader would
    serve and pass the same validation. A tier whose identifiers this
    interpreter's Unicode tables reject cannot be read here: write a history
    on the Python the release tooling uses.

    Raises:
        WordHistoryError: When the directory states no release number.
        LanguagePackError: When a tier does not load.
    """
    release = read_pack_version(module_dir)
    if release is None:
        raise WordHistoryError(
            f"{module_dir}: the pack states no release number in __init__.py"
        )
    loader = _OneDirectoryLoader(f"{target}-{language}", module_dir)
    words: WordSet = {}
    for tier in _tier_versions(module_dir / "packs"):
        pack = loader.load(language, target, tier, enforce_min_interpreter=False)
        words[tier] = {
            section: dict(getattr(pack, section)) for section in WORD_SECTIONS
        }
    if not words:
        raise WordHistoryError(f"{module_dir}: the pack has no Python tier")
    return release, words


def _encode(words: WordSet) -> dict[str, TierWords]:
    """Each tier after the oldest as what it adds or spells differently."""
    encoded: dict[str, TierWords] = {}
    previous: TierWords | None = None
    for tier in sorted(words, key=_tier_key):
        current = {
            section: dict(words[tier].get(section, {})) for section in WORD_SECTIONS
        }
        if previous is None:
            encoded[tier] = current
        else:
            delta: TierWords = {}
            for section in WORD_SECTIONS:
                dropped = set(previous[section]) - set(current[section])
                if dropped:
                    raise WordHistoryError(
                        f"tier {tier} drops {section} terms the tier before it has: "
                        f"{', '.join(sorted(dropped))}"
                    )
                changed = {
                    term: word
                    for term, word in current[section].items()
                    if previous[section].get(term) != word
                }
                if changed:
                    delta[section] = changed
            encoded[tier] = delta
        previous = current
    return encoded


def _decode(encoded: Mapping[str, Any], where: str) -> WordSet:
    """Each tier in full, from the oldest written whole and later deltas."""
    if not isinstance(encoded, Mapping) or not encoded:
        raise WordHistoryError(f"{where}: a word set must map tiers to words")
    if len(encoded) > MAX_TIERS:
        raise WordHistoryError(f"{where}: more than {MAX_TIERS} tiers")
    words: WordSet = {}
    running: TierWords = {section: {} for section in WORD_SECTIONS}
    for tier in sorted(
        encoded, key=lambda t: _tier_key(t) if isinstance(t, str) else (0, 0)
    ):
        if not isinstance(tier, str) or not _TIER.match(tier):
            raise WordHistoryError(
                f"{where}: {tier!r} is not a Python tier such as 3.13"
            )
        sections = encoded[tier]
        if not isinstance(sections, Mapping):
            raise WordHistoryError(f"{where}, tier {tier}: words must be a mapping")
        unknown = set(sections) - set(WORD_SECTIONS)
        if unknown:
            raise WordHistoryError(
                f"{where}, tier {tier}: unknown sections {', '.join(sorted(map(str, unknown)))}"
            )
        for section in WORD_SECTIONS:
            entries = sections.get(section, {})
            if not isinstance(entries, Mapping) or not all(
                isinstance(term, str) and isinstance(word, str)
                for term, word in entries.items()
            ):
                raise WordHistoryError(
                    f"{where}, tier {tier}: {section} must map terms to words, as text"
                )
            running[section] = {**running[section], **entries}
            if len(running[section]) > MAX_TERMS:
                raise WordHistoryError(
                    f"{where}, tier {tier}: more than {MAX_TERMS} {section} terms"
                )
        words[tier] = {section: dict(running[section]) for section in WORD_SECTIONS}
    return words


def new_history(language: str, target: str = "python") -> dict[str, Any]:
    """An empty history for one pack."""
    return {
        "format": HISTORY_FORMAT,
        "target": target,
        "language": language,
        "releases": {},
        "words": {},
    }


def add_release(
    history: Mapping[str, Any], release: str, words: WordSet
) -> dict[str, Any]:
    """``history`` with ``release`` and its words added; the input is unchanged.

    Raises:
        WordHistoryError: When ``release`` is not a release number, or is
            already in the history with other words.
    """
    if not PACK_VERSION_PATTERN.match(release):
        raise WordHistoryError(
            f"{release!r} is not a pack release number such as 0.0.5"
        )
    digest = words_digest(words)
    known = history["releases"].get(release)
    if known is not None and known != digest:
        pack = history["language"]
        if history.get("target", "python") != "python":
            pack = f"{history['target']}/{pack}"
        raise WordHistoryError(
            f"{pack} {release} is already in the history with other "
            "words; a release's words never change"
        )
    updated = json.loads(json.dumps(history))
    updated["releases"][release] = digest
    updated["words"].setdefault(digest, _encode(words))
    updated["releases"] = dict(
        sorted(updated["releases"].items(), key=lambda item: release_key(item[0]))
    )
    return updated


def dump_history(history: Mapping[str, Any]) -> str:
    """A history as the text of its file: JSON with sorted keys, indented so
    a diff between two releases shows each word that changed on its own line."""
    return json.dumps(history, ensure_ascii=False, sort_keys=True, indent=1) + "\n"


def history_path(root: Path, language: str, target: str = "python") -> Path:
    """Where a pack's history file sits under a history directory."""
    return root / target / f"{language}.json"


@dataclass(frozen=True)
class ReleaseWords:
    """One release's words for one Python tier, as the localizer uses them."""

    language: str
    target: str
    release: str
    tier: str
    keywords: dict[str, str] = field(default_factory=dict)
    builtins: dict[str, str] = field(default_factory=dict)
    exceptions: dict[str, str] = field(default_factory=dict)
    implicit_params: dict[str, str] = field(default_factory=dict)

    def as_pack(self) -> LanguagePack:
        """These words as a loaded pack, checked by the schema the loader uses.

        Raises:
            PackValidationError: When the words fail the pack schema, as the
                loader would refuse them.
        """
        data = {
            "language": self.language,
            "target": self.target,
            "version": self.tier,
            "keywords": dict(self.keywords),
            "builtins": dict(self.builtins),
            "exceptions": dict(self.exceptions),
            "implicit_params": dict(self.implicit_params),
        }
        schema = SchemaValidator.validate_pack(
            data, Path(f"<history {self.language} {self.release} {self.tier}>")
        )
        return LanguagePack(
            language=schema.language,
            target=schema.target,
            version=schema.version,
            keywords=dict(schema.keywords),
            builtins=dict(schema.builtins),
            exceptions=dict(schema.exceptions),
            implicit_params=dict(schema.implicit_params),
            metadata=LanguagePackMetadata().model_copy(
                update={"pack_version": self.release}
            ),
        )


class WordHistory:
    """One pack's history, checked when read."""

    def __init__(self, data: Any, source: str) -> None:
        self.source = source
        #: The checked file contents, for a writer adding a release.
        self.data: dict[str, Any] = data
        if not isinstance(data, dict):
            raise WordHistoryError(f"{source}: a history file holds one JSON object")
        expected = {"format", "target", "language", "releases", "words"}
        if set(data) != expected:
            raise WordHistoryError(
                f"{source}: a history holds exactly {', '.join(sorted(expected))}"
            )
        if data["format"] != HISTORY_FORMAT:
            raise WordHistoryError(
                f"{source}: format {data['format']!r} is not one this release reads "
                f"({HISTORY_FORMAT})"
            )
        if not isinstance(data["language"], str) or not isinstance(data["target"], str):
            raise WordHistoryError(f"{source}: language and target must be text")
        self.language: str = data["language"]
        self.target: str = data["target"]
        releases, words = data["releases"], data["words"]
        if not isinstance(releases, dict) or not isinstance(words, dict):
            raise WordHistoryError(f"{source}: releases and words must be objects")
        if len(words) > MAX_WORD_SETS or len(releases) > MAX_WORD_SETS:
            raise WordHistoryError(f"{source}: more than {MAX_WORD_SETS} releases")
        self._words: dict[str, WordSet] = {}
        for digest, encoded in words.items():
            if not isinstance(digest, str) or not _DIGEST.match(digest):
                raise WordHistoryError(f"{source}: {digest!r} is not a word-set digest")
            decoded = _decode(encoded, f"{source}, {digest[:15]}")
            if words_digest(decoded) != digest:
                raise WordHistoryError(
                    f"{source}: the words under {digest[:15]}... do not match their "
                    "digest; the file was changed after it was written"
                )
            self._words[digest] = decoded
        self._releases: dict[str, str] = {}
        for release, digest in releases.items():
            if not isinstance(release, str) or not PACK_VERSION_PATTERN.match(release):
                raise WordHistoryError(f"{source}: {release!r} is not a release number")
            if digest not in self._words:
                raise WordHistoryError(
                    f"{source}: {release} names words the file lacks"
                )
            self._releases[release] = digest

    @classmethod
    def load(cls, path: Path) -> WordHistory:
        """Read and check one history file.

        Raises:
            WordHistoryError: When it cannot be read or fails a check.
        """
        try:
            if not path.is_file():
                raise WordHistoryError(f"{path}: not a file")
            with open(path, "rb") as fh:
                raw = fh.read(MAX_HISTORY_BYTES + 1)
        except OSError as exc:
            raise WordHistoryError(f"{path}: cannot be read ({exc})") from exc
        if len(raw) > MAX_HISTORY_BYTES:
            raise WordHistoryError(f"{path}: larger than a history file can be")
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError, RecursionError) as exc:
            raise WordHistoryError(f"{path}: not JSON in UTF-8 ({exc})") from exc
        history = cls(data, str(path))
        if path.stem != history.language or path.parent.name != history.target:
            raise WordHistoryError(
                f"{path}: holds {history.target} {history.language}, which belongs in "
                f"{history.target}/{history.language}.json"
            )
        return history

    def releases(self) -> list[str]:
        """Every release the history holds, oldest first."""
        return sorted(self._releases, key=release_key)

    def __contains__(self, release: object) -> bool:
        return release in self._releases

    def digest(self, release: str) -> str | None:
        """The digest of a release's words, or None when the history lacks it."""
        return self._releases.get(release)

    def same_words(self, first: str, second: str) -> bool | None:
        """Whether two releases have the same words; None when one is unknown."""
        a, b = self._releases.get(first), self._releases.get(second)
        if a is None or b is None:
            return None
        return a == b

    def tiers(self, release: str) -> list[str]:
        """The Python tiers a release has, oldest first."""
        return sorted(self._words[self._releases[release]], key=_tier_key)

    def words(self, release: str, python_version: str) -> ReleaseWords:
        """A release's words for ``python_version``, served as ``load`` serves
        a tier: the tier itself, or the newest tier for a newer interpreter of
        the same major version, never an older interpreter a newer tier.

        Raises:
            WordHistoryError: When the release is unknown, or no tier serves
                ``python_version``.
        """
        digest = self._releases.get(release)
        if digest is None:
            raise WordHistoryError(
                f"the word history has no {self.language} {release}; it has "
                f"{', '.join(self.releases()) or 'none'}"
            )
        tier = serve_tier(self.tiers(release), python_version)
        if tier is None:
            raise WordHistoryError(
                f"{self.language} {release} has no tier for Python {python_version}"
            )
        sections = self._words[digest][tier]
        return ReleaseWords(
            language=self.language,
            target=self.target,
            release=release,
            tier=tier,
            **{section: dict(sections[section]) for section in WORD_SECTIONS},
        )


def serve_tier(tiers: Iterable[str], python_version: str) -> str | None:
    """The tier ``LanguagePackLoader.load`` would serve for ``python_version``
    from these tiers, or None: the tier itself; the newest tier when the
    version is newer than every tier within the same major version; never a
    newer tier to an older interpreter."""
    ordered = sorted(tiers, key=_tier_key)
    if python_version in ordered:
        return python_version
    requested = _parse_xy(python_version)
    if requested is None or not ordered:
        return None
    newest = _tier_key(ordered[-1])
    if requested > newest and requested[0] == newest[0]:
        return ordered[-1]
    return None


def installed_history_root() -> Path | None:
    """The history directory of the installed ``legesher-packs``, or None
    when that package is not installed or carries none. Found the way the
    loader finds the package, so the history and the tables it serves come
    from one installation. When ``LEGESHER_PACKS_DIR`` names a pack tree,
    the history is that tree's ``history/`` or none, never the installed
    package's: it would describe other tables."""
    package = packs_root()
    if package is None:
        return None
    root = package / HISTORY_DIRNAME
    return root if root.is_dir() else None


def load_history(
    language: str, target: str = "python", root: Path | None = None
) -> WordHistory | None:
    """One pack's history from ``root`` (default: the installed one), or
    None when there is none for the pack.

    Raises:
        WordHistoryError: When the file is there and fails a check.
    """
    root = root if root is not None else installed_history_root()
    if root is None:
        return None
    path = history_path(root, language, target)
    if not path.exists():
        return None
    return WordHistory.load(path)


def installed_words(
    language: str, python_version: str, target: str = "python"
) -> ReleaseWords:
    """The installed pack's words, as a history serves a release's.

    Raises:
        PackNotFoundError: When no pack is installed for the language.
    """
    loader = LanguagePackLoader()
    pack = loader.load(language, target, python_version)
    release = pack.metadata.pack_version if pack.metadata else None
    if release is None:
        raise PackNotFoundError(language, target, python_version, "<no release number>")
    return ReleaseWords(
        language=language,
        target=target,
        release=release,
        tier=pack.version,
        **{section: dict(getattr(pack, section)) for section in WORD_SECTIONS},
    )


__all__ = [
    "HISTORY_FORMAT",
    "WORD_SECTIONS",
    "ReleaseWords",
    "WordHistory",
    "WordHistoryError",
    "add_release",
    "dump_history",
    "history_path",
    "installed_history_root",
    "installed_words",
    "load_history",
    "new_history",
    "release_key",
    "serve_tier",
    "words_digest",
    "words_of_pack",
]
