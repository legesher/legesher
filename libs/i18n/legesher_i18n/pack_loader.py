"""Language pack loading with inheritance support.

This module implements the core functionality for loading language packs,
resolving inheritance chains, merging keyword translations, and caching results.
"""

import importlib.util
import logging
import os
import re
import threading
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from .exceptions import (
    CircularInheritanceError,
    LanguagePackError,
    MaxInheritanceDepthError,
    PackNotFoundError,
    PackValidationError,
    PathTraversalError,
    UnsupportedInterpreterError,
)
from .data_contract import MAX_PACK_FILE_BYTES
from .schema_validator import LanguagePackMetadata, SchemaValidator

logger = logging.getLogger(__name__)


MAX_INHERITANCE_DEPTH = 10

# A pack version is either an ``X.Y`` Python version or the literal ``default``.
# ``_get_pack_path`` joins this directly into a filename (``{version}.yml``), so
# an unvalidated value like ``../../../../etc/passwd`` would be a path-traversal
# primitive. The loader validates ``version`` against this pattern before any
# filesystem join (closes the gap; the ``extends`` field has its own guard).
_VERSION_PATTERN = re.compile(r"^(\d+\.\d+|default)$")

#: The import name of the ``legesher-packs`` distribution.
PACKS_PACKAGE = "legesher_packs"

#: Environment variable that names a pack tree to read in place of the
#: installed ``legesher-packs``. For development: the monorepo's
#: ``libs/i18n/language-packs``, or any directory laid out the same way.
PACKS_DIR_ENV = "LEGESHER_PACKS_DIR"


def _packs_package_root() -> Path | None:
    """The directory of the installed ``legesher-packs``, or None.

    Found with ``find_spec``, so discovery imports nothing from the package.
    The directory holds one folder per target language, laid out like the
    pack tree it was built from, so a pack's release number (its
    ``__init__.py``) sits in the same directory as its tables.
    """
    try:
        spec = importlib.util.find_spec(PACKS_PACKAGE)
    except (ImportError, ValueError) as error:
        logger.debug(f"{PACKS_PACKAGE} not usable: {error}")
        return None
    if spec is None or not spec.submodule_search_locations:
        return None
    return Path(next(iter(spec.submodule_search_locations)))


def _packs_dir_override() -> Path | None:
    """The directory ``PACKS_DIR_ENV`` names, or None when it is not set.

    Raises:
        LanguagePackError: When the variable is set to a relative path or to
            something that is not a directory. A path that is wrong must not
            fall back to the installed packs without a word.
    """
    value = os.environ.get(PACKS_DIR_ENV)
    return _named_packs_dir(value, PACKS_DIR_ENV) if value else None


def _named_packs_dir(value: str | os.PathLike[str], named_by: str) -> Path:
    """The pack tree ``value`` names, checked; ``named_by`` is what named it.

    Raises:
        LanguagePackError: For a relative path or one that is not a directory.
    """
    shown = os.fspath(value)
    root = Path(value)
    if not root.is_absolute():
        raise LanguagePackError(
            f"{named_by} is {shown!r}: give an absolute path, so every "
            "process reads the same directory"
        )
    if not root.is_dir():
        raise LanguagePackError(f"{named_by} is {shown!r}, which is not a directory")
    return root


def packs_root() -> Path | None:
    """The one directory packs are read from, or None when there is none.

    The directory ``PACKS_DIR_ENV`` names when it is set, otherwise the
    installed ``legesher-packs``. Never both: the tables, each pack's release
    number and the word history all come from this one directory.

    The variable is read when a loader discovers its packs, and a loader
    keeps what it discovered and loaded. After the variable changes in a
    running process, ``LanguagePackLoader.clear_cache`` reads the new
    directory; ``refresh_discovery`` alone keeps the packs already loaded. A
    loader made with ``packs_dir`` reads that tree and not this one.

    Raises:
        LanguagePackError: When ``PACKS_DIR_ENV`` is set and cannot be used.
    """
    override = _packs_dir_override()
    return override if override is not None else _packs_package_root()


def _parse_xy(version: str) -> tuple[int, int] | None:
    """Parse a leading ``X.Y`` from a version string, ignoring any suffix.

    Returns ``(major, minor)`` or ``None`` when there is no ``X.Y`` prefix (e.g.
    ``"default"``), so callers can skip a comparison they cannot make.
    """
    match = re.match(r"^(\d+)\.(\d+)", version)
    return (int(match.group(1)), int(match.group(2))) if match else None


def _tier_versions(packs_dir: Path) -> list[str]:
    """The ``X.Y`` tiers in one pack's ``packs`` directory, oldest first.

    ``default.yml`` is not a tier. A file is a tier only if its stem is a name
    ``load()`` would accept, so nothing here can name a file ``load()`` refuses.
    """
    if not packs_dir.is_dir():
        return []
    stems = {
        path.stem
        for path in packs_dir.glob("*.yml")
        if path.stem != "default" and _VERSION_PATTERN.match(path.stem)
    }
    return sorted(stems, key=lambda v: _parse_xy(v) or (0, 0))


#: ``(target, requested, served)`` already reported by the newest-tier rule, so
#: each is logged once per process however many packs and loaders reach it.
_REPORTED_NEWER_REQUESTS: set[tuple[str, str, str]] = set()
_REPORTED_LOCK = threading.Lock()


def _report_newer_request(target: str, requested: str, served: str) -> None:
    """Log, once per process, that a request newer than every tier was served."""
    key = (target, requested, served)
    with _REPORTED_LOCK:
        if key in _REPORTED_NEWER_REQUESTS:
            return
        _REPORTED_NEWER_REQUESTS.add(key)
    # INFO, not WARNING: the CLI configures no logging, so a warning would
    # print on every `legesher run` and on every git clean-filter call.
    name = target.capitalize()
    logger.info(
        "Language packs without a %s %s tier are served their newest tier "
        "(%s here; logged once). Terms added in %s %s stay in English until "
        "a pack carries that tier.",
        name,
        requested,
        served,
        name,
        requested,
    )


#: A pack's release number: three dot-separated numbers in ASCII digits with
#: no leading zero (``0.0.5``, never ``0.0.05``), so one release has one
#: spelling and two numbers compare as text. ``[0-9]``, not ``\d``, which also
#: matches other scripts' digits, and ``\Z``, not ``$``, which also matches
#: before a final newline.
PACK_VERSION_PATTERN = re.compile(
    r"^(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z"
)

#: The ``__version__`` line, as ``scripts/require_pack_version_bump.py`` reads
#: it. The loader is stricter than that hook: it refuses a file with more than
#: one such line, where the hook takes the first.
_VERSION_IN_INIT = re.compile(r'^__version__\s*=\s*"(?P<version>[^"]+)"', re.M)

#: Bytes of a pack's ``__init__.py`` read for its version; the file is a few
#: hundred bytes, so anything larger is not a pack's.
_MAX_INIT_BYTES = 64 * 1024


def read_pack_version(module_dir: Path) -> str | None:
    """The release number a pack directory states, or ``None`` (CORE-1893).

    ``module_dir`` is a pack's module directory, the one that holds
    ``packs/``; the number is ``__version__`` in its ``__init__.py``. The
    file is read as text and never imported or run, so a pack cannot run
    code by being asked its version.

    ``None`` when the file is missing or not a regular file, unreadable,
    larger than a pack's ``__init__.py`` can be, names ``__version__`` on
    more than one line, or names something that is not a release number
    (``0.0.5``).
    """
    init = module_dir / "__init__.py"
    try:
        # A regular file only (a FIFO would block the read), and never more
        # than the cap, whatever the file system reports as its size.
        if not init.is_file():
            return None
        with open(init, "rb") as fh:
            data = fh.read(_MAX_INIT_BYTES + 1)
        if len(data) > _MAX_INIT_BYTES:
            return None
        text = data.decode("utf-8")
    except (OSError, ValueError):
        return None
    found = [match.group("version") for match in _VERSION_IN_INIT.finditer(text)]
    if len(found) != 1 or not PACK_VERSION_PATTERN.match(found[0]):
        return None
    return found[0]


@dataclass(frozen=True)
class LanguagePack:
    """Immutable representation of a loaded language pack.

    Attributes:
        language: Language code (e.g., 'es', 'ar')
        target: Target programming language (e.g., 'python')
        version: Python version string (e.g., '3.10', '3.13')
        keywords: Merged keyword translations from pack + inheritance
        builtins: Merged builtin function translations
        exceptions: Merged exception type translations
        implicit_params: Merged translations for Python conventions like
            ``self`` and ``cls`` (CORE-710). Distinct from ``keywords``
            because they aren't Python reserved words; treated
            deterministically by the translator regardless.
        members: Merged member/property-name translations — labels bounded
            by their receiver, for member-bearing targets such as JavaScript
            (CORE-1582). Empty for Python packs.
        symbols: What each Python symbol is CALLED in this language, keyed
            by the slug from :mod:`legesher_i18n.vocabulary_definitions`
            (CORE-1396). Prose for teaching text and error messages — never
            substituted into code. Empty until a language's vocabulary is
            generated.
        variable_conventions: The idiomatic short name for each variable
            ROLE (``loop_index`` -> ``i``), CORE-1396. Advice for a human
            writing new code, not a substitution the engine performs.
        messages: Localized error-message entries, by implementation
            (``cpython``) and then by catalog key
            (``NameError.not_defined``), merged per key along the
            inheritance chain (CORE-2630). Each entry carries ``text`` and
            ``src``. These are the pack's raw entries: an entry is used
            only after the message catalog has checked it against the
            English side. Empty when the pack carries no messages.
        metadata: Optional metadata about the pack. Its ``pack_version`` is
            the pack's release number (``0.0.5``), which ``version`` is not:
            the loader fills it from the pack's own ``__init__.py``
            (CORE-1893), and it is ``None`` when that file states none.
        extends: Optional path to parent pack (for reference)
        inheritance_chain: List of pack paths in inheritance order
    """

    language: str
    target: str
    version: str
    keywords: dict[str, str] = field(default_factory=dict)
    builtins: dict[str, str] = field(default_factory=dict)
    exceptions: dict[str, str] = field(default_factory=dict)
    implicit_params: dict[str, str] = field(default_factory=dict)
    members: dict[str, str] = field(default_factory=dict)
    symbols: dict[str, str] = field(default_factory=dict)
    variable_conventions: dict[str, str] = field(default_factory=dict)
    messages: dict[str, dict[str, dict[Any, Any]]] = field(default_factory=dict)
    metadata: LanguagePackMetadata | None = None
    extends: str | None = None
    inheritance_chain: list[str] = field(default_factory=list)

    def get_keyword_translation(self, keyword: str) -> str | None:
        """Get translation for a specific keyword.

        Looks up the term in ``keywords`` first, then falls back to
        ``implicit_params``. The keyword section always wins on conflict,
        so any term that is both a true Python keyword and a Legesher
        reserved word is resolved as the keyword.

        Args:
            keyword: English keyword to translate

        Returns:
            Translated keyword, or None if not found in either section
        """
        return self.keywords.get(keyword) or self.implicit_params.get(keyword)

    def get_builtin_translation(self, builtin: str) -> str | None:
        """Get translation for a specific builtin function.

        Args:
            builtin: English builtin name to translate

        Returns:
            Translated builtin name, or None if not found
        """
        return self.builtins.get(builtin)

    def get_exception_translation(self, exception: str) -> str | None:
        """Get translation for a specific exception type.

        Args:
            exception: English exception name to translate (e.g., 'ValueError')

        Returns:
            Translated exception name, or None if not found
        """
        # Try lowercase first (our internal convention), then original case
        return self.exceptions.get(exception.lower()) or self.exceptions.get(exception)

    def get_implicit_param_translation(self, implicit_param: str) -> str | None:
        """Get translation for a specific reserved word (CORE-710).

        Reserved words are Python conventions like ``self`` and ``cls`` that
        Legesher treats deterministically even though Python itself does not
        reserve them. This is the canonical accessor — prefer it over
        ``get_keyword_translation`` when callers know they're working with
        a reserved word.

        Args:
            implicit_param: English reserved word to translate (e.g., 'self')

        Returns:
            Translated reserved word, or None if not found
        """
        return self.implicit_params.get(implicit_param)

    def has_keyword(self, keyword: str) -> bool:
        """Check if pack contains a keyword translation.

        Args:
            keyword: Keyword to check

        Returns:
            True if keyword is in the pack
        """
        return keyword in self.keywords

    def has_implicit_param(self, implicit_param: str) -> bool:
        """Check if pack contains a reserved word translation (CORE-710).

        Args:
            implicit_param: Reserved word to check (e.g., 'self', 'cls')

        Returns:
            True if implicit_param is in the pack's implicit_params section
        """
        return implicit_param in self.implicit_params

    def get_symbol_name(self, slug: str) -> str | None:
        """What this language calls the symbol identified by *slug*.

        Args:
            slug: A slug from :data:`legesher_i18n.vocabulary_definitions.SYMBOLS`
                (e.g. ``"colon"``, ``"underscore"``, ``"indentation"``).

        Returns:
            The localized name, or None when this pack carries no symbol
            vocabulary. Callers rendering teaching text should fall back to
            the canonical English name from ``vocabulary_definitions`` and
            say so, rather than silently mixing languages.
        """
        return self.symbols.get(slug)

    def get_variable_convention(self, role: str) -> str | None:
        """The idiomatic short name this language uses for *role*.

        Args:
            role: A slug from
                :data:`legesher_i18n.vocabulary_definitions.VARIABLE_CONVENTIONS`
                (e.g. ``"loop_index"``, ``"throwaway"``).

        Returns:
            The recommended name, or None when this pack carries no
            variable conventions.
        """
        return self.variable_conventions.get(role)

    def __repr__(self) -> str:
        """String representation of language pack."""
        return (
            f"LanguagePack(language={self.language}, target={self.target}, "
            f"version={self.version}, keywords={len(self.keywords)}, "
            f"builtins={len(self.builtins)}, exceptions={len(self.exceptions)}, "
            f"implicit_params={len(self.implicit_params)}, members={len(self.members)}, "
            f"symbols={len(self.symbols)}, "
            f"variable_conventions={len(self.variable_conventions)}, "
            f"messages={sum(len(entries) for entries in self.messages.values())})"
        )


class LanguagePackLoader:
    """Load language packs with inheritance resolution and caching.

    Discovers packs (see :meth:`_discover_packs`) from the installed
    ``legesher-packs``, or from the one directory ``LEGESHER_PACKS_DIR`` or
    ``packs_dir`` names. Resolves ``extends:`` chains at load time, merges
    parent keyword, builtin, and exception translations, and caches results
    via LRU for repeated lookups. Thread-safe.

    Example:
        >>> loader = LanguagePackLoader()
        >>> pack = loader.load("es", "python", "3.13")
        >>> pack.get_keyword_translation("def")
        'definir'
    """

    def __init__(self, packs_dir: str | os.PathLike[str] | None = None) -> None:
        """Initialize the loader. Packs are discovered on first use.

        Args:
            packs_dir: A pack tree (an absolute path) this loader reads in
                place of the installed ``legesher-packs`` and of
                ``LEGESHER_PACKS_DIR``. For a tool that walks a pack tree and
                must load the files it walks, whatever is installed.

        Raises:
            LanguagePackError: When ``packs_dir`` is a relative path or is
                not a directory.
        """
        self._packs_dir: Path | None = (
            None if packs_dir is None else _named_packs_dir(packs_dir, "packs_dir")
        )
        self._discovered_packs: dict[str, Path] | None = None

    @staticmethod
    def _scan_pack_root(root: Path, discovered: dict[str, Path], label: str) -> None:
        """Scan a pack root directory and add discovered packs.

        Iterates over {root}/{target}/{lang}/legesher_i18n_{target}_{lang}/packs/
        and registers each valid pack in *discovered* (skipping duplicates).

        Args:
            root: Directory containing target/lang subdirectories.
            discovered: Accumulator dict; new packs are added in-place.
            label: Human-readable source label for debug logging.
        """
        for target_dir in root.iterdir():
            if target_dir.is_dir():
                target = target_dir.name
                for lang_dir in target_dir.iterdir():
                    if lang_dir.is_dir():
                        module_name = f"legesher_i18n_{target}_{lang_dir.name}"
                        module_dir = lang_dir / module_name
                        if module_dir.exists() and (module_dir / "packs").exists():
                            pack_key = f"{target}-{lang_dir.name}"
                            if pack_key not in discovered:
                                discovered[pack_key] = module_dir
                                logger.debug(
                                    f"Discovered {label} pack: {pack_key} at {module_dir}"
                                )

    def _discover_packs(self) -> dict[str, Path]:
        """Discover all available language packs.

        The source is the installed ``legesher-packs`` (import name
        ``legesher_packs``). ``legesher-i18n`` requires it and carries no
        pack file itself. No pack is published as a distribution of its
        own, so an installed ``legesher-i18n-{target}-{lang}`` is not a
        source (CORE-2414).

        For development, the environment variable ``LEGESHER_PACKS_DIR``
        names a pack tree (an absolute path, such as a checkout's
        ``libs/i18n/language-packs``) that is read in place of it.
        A value that cannot be used raises, and so does a directory that
        holds no pack; neither falls back to the installed packs. A loader
        made with ``packs_dir`` reads that tree the same way, whatever the
        variable says.

        A source has the layout ``{root}/{target}/{lang}/
        legesher_i18n_{target}_{lang}/``, so a pack's tables and its
        ``__init__.py`` always come from one directory.

        Raises:
            LanguagePackError: When ``LEGESHER_PACKS_DIR`` or ``packs_dir``
                names no usable pack tree.

        Returns:
            Dictionary mapping pack keys to their base paths.
            Keys are formatted as "{target}-{lang}" (e.g., "python-ar").
            Values are Path objects to the package directory containing packs/.

        Example:
            {
                "python-ar": Path("/path/to/legesher_i18n_python_ar"),
                "python-es": Path("/path/to/legesher_i18n_python_es"),
            }
        """
        if self._discovered_packs is not None:
            return self._discovered_packs

        discovered: dict[str, Path] = {}

        if self._packs_dir is not None:
            override, named_by = self._packs_dir, "packs_dir"
        else:
            override, named_by = _packs_dir_override(), PACKS_DIR_ENV
        if override is not None:
            self._scan_pack_root(override, discovered, named_by)
            if not discovered:
                raise LanguagePackError(
                    f"{named_by} is {str(override)!r}, which holds no pack: "
                    "expected <target>/<language>/"
                    "legesher_i18n_<target>_<language>/packs/ under it"
                )
            self._discovered_packs = discovered
            return discovered

        # The installed legesher-packs. A source checkout or an editable
        # install of it holds no pack folders, so it adds nothing here.
        package_root = _packs_package_root()
        if package_root is not None and package_root.is_dir():
            self._scan_pack_root(package_root, discovered, PACKS_PACKAGE)

        if not discovered:
            logger.warning(
                "No language pack found: "
                + (
                    f"{PACKS_PACKAGE} is not installed, or is not on sys.path"
                    if package_root is None
                    else f"{PACKS_PACKAGE} at {package_root} holds no pack "
                    "(a source checkout or an editable install)"
                )
                + f". Install legesher-packs, or set {PACKS_DIR_ENV} to a pack tree."
            )

        self._discovered_packs = discovered
        return discovered

    @lru_cache(maxsize=32)
    def load(
        self,
        language: str,
        target: str = "python",
        version: str | None = None,
        enforce_min_interpreter: bool = True,
        strict: bool = False,
    ) -> LanguagePack:
        """Load a language pack with full inheritance resolution.

        This method is thread-safe and caches results using lru_cache.

        Which tier is served (one rule for every surface):

        * The pack's ``{version}.yml`` when it has one.
        * When ``version`` is newer than every tier the pack has, within the
          same major version, the pack's newest tier. Tiers only grow, so a newer interpreter parses every
          older tier; on Python 3.15 with packs up to 3.14, the 3.14 tier is
          served. The newest tier is this pack's own, not the newest across
          all packs. Logged once per process, at INFO.
        * Never downward: when ``version`` is below the pack's floor (the
          ``python_version_min`` of its oldest tier, or that tier itself when
          it declares none), ``UnsupportedInterpreterError``.
          An older interpreter is never served a newer tier.
        * A tier missing from the middle of a pack is not filled from a
          neighbour: ``PackNotFoundError``.

        The returned pack's ``version`` is the tier actually served.

        Args:
            language: Language code (e.g., 'es', 'ar')
            target: Target programming language (default: 'python')
            version: Python version (e.g., '3.10', '3.13')
                    If None, attempts to load default pack
            enforce_min_interpreter: When True (the default) and ``version`` is
                an ``X.Y`` string, refuse a pack whose ``python_version_min``
                exceeds it — its identifiers would ``SyntaxError`` on that
                interpreter (e.g. Sinhala ZWJ conjuncts need 3.13+, CORE-1318).
                Tooling that inspects the raw pack without running translated
                code (the auditor, exporters) passes ``False``.
            strict: When True, warn on loading any pack whose
                ``metadata.review_status`` is not ``official`` (CORE-1453
                trust tiers). Default False — experimental packs load
                silently, matching the ship-experimental-packs policy.

        Returns:
            Loaded LanguagePack with merged keywords from inheritance

        Raises:
            PackNotFoundError: If there is no pack for the language, or no tier
                to serve for ``version`` (includes available languages)
            CircularInheritanceError: If circular inheritance detected
            MaxInheritanceDepthError: If inheritance too deep
            UnsupportedInterpreterError: If ``enforce_min_interpreter`` is True
                and ``version`` is below the served tier's
                ``python_version_min``, or below the pack's floor
            ValueError: If ``version`` is not ``X.Y`` or ``"default"``
                (path-traversal guard, since version is joined into a filename)
        """
        # Path-traversal guard: ``version`` is joined directly into the pack
        # filename, so reject anything that isn't a bare ``X.Y`` version or the
        # literal ``default`` before touching the filesystem. ``None`` is fine
        # (loads ``default.yml``). This is intentionally placed *before* the
        # lru_cache-backed body runs so a malicious arg never reaches disk.
        if version is not None and not _VERSION_PATTERN.match(version):
            raise ValueError(
                f"Invalid pack version '{version}': must match X.Y (e.g. "
                "'3.13') or be 'default'. Refusing to join into a filename "
                "(path-traversal guard)."
            )

        # Build pack path
        pack_path = self._get_pack_path(language, target, version)

        if not pack_path.exists() and version is not None:
            served = self._tier_for_missing_file(
                language, target, version, enforce_min_interpreter
            )
            if served is not None:
                pack_path = self._get_pack_path(language, target, served)

        if not pack_path.exists():
            # Get list of available languages for helpful error message
            available = self.list_available_languages(target)
            raise PackNotFoundError(
                language,
                target,
                version or "default",
                str(pack_path),
                available_languages=available,
            )

        # Load with inheritance
        pack_data, inheritance_chain = self._resolve_inheritance(pack_path, set())

        # Validate merged pack
        pack_schema = SchemaValidator.validate_pack(pack_data, pack_path)

        # Interpreter-floor guard: a pack whose declared minimum exceeds the
        # version we are loading FOR contains identifiers that only parse on the
        # newer interpreter (the Sinhala ZWJ conjuncts, CORE-1318). Refuse loudly
        # here rather than letting a SyntaxError surface in the user's code.
        # Skipped when ``version`` is None (no target to compare) or on the
        # auditor/exporter bypass, which inspect the raw pack without running it.
        if enforce_min_interpreter and version is not None:
            self._enforce_min_interpreter(pack_schema, version, language)

        # The release number comes from the directory the tables came from
        # (``<module>/packs/<tier>.yml``), never from a distribution's
        # metadata: the loader can serve one copy's tables while another
        # copy is installed (CORE-1893). ``model_copy`` sets it without
        # running the validator that refuses it in pack data.
        metadata = (pack_schema.metadata or LanguagePackMetadata()).model_copy(
            update={"pack_version": read_pack_version(pack_path.parent.parent)}
        )

        # Create immutable LanguagePack
        pack = LanguagePack(
            language=pack_schema.language,
            target=pack_schema.target,
            version=pack_schema.version,
            keywords=dict(pack_schema.keywords),  # Copy to ensure immutability
            builtins=dict(pack_schema.builtins),
            exceptions=dict(pack_schema.exceptions),
            implicit_params=dict(pack_schema.implicit_params),
            members=dict(pack_schema.members),
            symbols=dict(pack_schema.symbols),
            variable_conventions=dict(pack_schema.variable_conventions),
            messages={
                implementation: {key: dict(entry) for key, entry in entries.items()}
                for implementation, entries in pack_schema.messages.items()
            },
            metadata=metadata,
            extends=pack_schema.extends,
            inheritance_chain=inheritance_chain,
        )

        # Trust tiers (CORE-1453): in strict mode, anything below `official`
        # on the review ladder loads with a warning, never silently.
        if strict:
            review_status = (
                pack.metadata.review_status if pack.metadata else "experimental"
            )
            if review_status != "official":
                logger.warning(
                    f"Language pack {language}/{target} has review_status="
                    f"'{review_status}' — not 'official'. Strict mode loads "
                    "it with this warning (CORE-1453 trust tiers)."
                )

        return pack

    @staticmethod
    def _enforce_min_interpreter(
        pack_schema: Any, requested_version: str, language: str
    ) -> None:
        """Refuse a pack that requires a newer interpreter than requested.

        No-op when the pack declares no ``python_version_min`` or when either
        version string lacks a parseable ``X.Y`` prefix (nothing to compare).

        Raises:
            UnsupportedInterpreterError: If ``python_version_min`` > requested.
        """
        metadata = pack_schema.metadata
        if metadata is None or not metadata.python_version_min:
            return
        required = _parse_xy(metadata.python_version_min)
        requested = _parse_xy(requested_version)
        if required is None or requested is None:
            return
        if requested < required:
            raise UnsupportedInterpreterError(
                language, metadata.python_version_min, requested_version
            )

    def _get_pack_path(self, language: str, target: str, version: str | None) -> Path:
        """Build path to language pack file.

        Resolves against discovered packs.
        Returns the expected pack location even when the file does not exist
        so the caller can report a helpful ``PackNotFoundError``.

        Args:
            language: Language code
            target: Target programming language
            version: Version string (or None for default)

        Returns:
            Path to pack file (may not exist)
        """
        discovered = self._discover_packs()
        pack_key = f"{target}-{language}"

        if pack_key in discovered:
            pack_dir = discovered[pack_key]
            filename = f"{version}.yml" if version else "default.yml"
            return pack_dir / "packs" / filename

        # Pack wasn't discovered — return a synthetic path so the caller's
        # existence check fails with a ``PackNotFoundError`` that names the
        # target/lang/version the user asked for.
        filename = f"{version}.yml" if version else "default.yml"
        return Path(f"<not-discovered>/{target}-{language}/packs/{filename}")

    def _tier_for_missing_file(
        self,
        language: str,
        target: str,
        version: str,
        enforce_min_interpreter: bool,
    ) -> str | None:
        """The tier ``load`` serves when the pack has no ``{version}.yml``.

        Upward only. A request newer than every tier this pack has gets the
        pack's newest tier. A request below the pack's floor raises
        ``UnsupportedInterpreterError`` when the floor is enforced. Anything
        else (no pack, no ``X.Y`` to compare, a gap inside the pack, or the
        floor bypassed) returns ``None`` and the caller raises
        ``PackNotFoundError``.

        Raises:
            UnsupportedInterpreterError: If ``enforce_min_interpreter`` is True
                and ``version`` is below the floor of the pack's oldest tier.
        """
        requested = _parse_xy(version)
        pack_dir = self._discover_packs().get(f"{target}-{language}")
        if requested is None or pack_dir is None:
            return None
        tiers = _tier_versions(pack_dir / "packs")
        if not tiers:
            return None

        newest = tiers[-1]
        newest_xy = _parse_xy(newest) or (0, 0)
        # Within one major version only: "tiers only grow" is a fact about
        # 3.x minor releases, and says nothing about a Python 4.
        if requested > newest_xy and requested[0] == newest_xy[0]:
            _report_newer_request(target, version, newest)
            return newest

        oldest = tiers[0]
        if enforce_min_interpreter and requested < (_parse_xy(oldest) or (0, 0)):
            # The floor is what the oldest tier declares; the tier itself when
            # it declares none or cannot be read.
            floor, declared_floor = oldest, False
            try:
                base = self.load(
                    language, target, oldest, enforce_min_interpreter=False
                )
            except LanguagePackError:
                base = None
            declared = (
                base.metadata.python_version_min if base and base.metadata else None
            )
            if declared and _parse_xy(declared):
                floor, declared_floor = declared, True
            if requested < (_parse_xy(floor) or (0, 0)):
                raise UnsupportedInterpreterError(
                    language, floor, version, declared=declared_floor
                )
        return None

    def _resolve_inheritance(
        self,
        pack_path: Path,
        visited: set[str],
    ) -> tuple[dict[str, Any], list[str]]:
        """Recursively resolve inheritance chain and merge packs.

        Args:
            pack_path: Path to current pack file
            visited: Set of already visited pack paths (for cycle detection)

        Returns:
            Tuple of (merged_pack_data, inheritance_chain)

        Raises:
            CircularInheritanceError: If circular inheritance detected
            MaxInheritanceDepthError: If chain exceeds max depth
            PathTraversalError: If path traversal attempt detected
        """
        pack_path_str = str(pack_path)

        # Check for circular inheritance
        if pack_path_str in visited:
            raise CircularInheritanceError(pack_path_str, visited)

        # Check max depth
        if len(visited) >= MAX_INHERITANCE_DEPTH:
            raise MaxInheritanceDepthError(pack_path_str, MAX_INHERITANCE_DEPTH)

        visited_copy = visited.copy()
        visited_copy.add(pack_path_str)

        # Data-contract size cap (CORE-1453): the DoS guard must fire before
        # the YAML parser ever sees the file.
        file_size = pack_path.stat().st_size
        if file_size > MAX_PACK_FILE_BYTES:
            raise PackValidationError(
                pack_path_str,
                [
                    f"Pack file size {file_size} bytes exceeds the "
                    f"data-contract cap of {MAX_PACK_FILE_BYTES} bytes "
                    "(CORE-1453 DoS guard)"
                ],
            )

        # Load current pack
        with open(pack_path, encoding="utf-8") as f:
            current_data = yaml.safe_load(f)

        if not current_data:
            current_data = {}

        # The release number has one source, the pack's ``__init__.py``
        # (CORE-1893). Checked for every file in the chain: ``metadata`` is
        # replaced whole by a child's, so a parent's statement would never
        # reach the schema check of the merged pack.
        file_metadata = (
            current_data.get("metadata") if isinstance(current_data, dict) else None
        )
        if isinstance(file_metadata, dict) and "pack_version" in file_metadata:
            raise PackValidationError(
                pack_path_str,
                [
                    "metadata.pack_version must not be stated in a pack file: "
                    "the loader fills it from __version__ in the pack's "
                    "__init__.py (CORE-1893)"
                ],
            )

        inheritance_chain = [pack_path_str]

        # Check if pack extends another
        extends = current_data.get("extends")

        if extends:
            # Security check: prevent path traversal. Normalize separators so
            # Windows-style `..\\foo.yml` is caught the same as posix-style
            # `../foo.yml`, then split into components. Using a component
            # check instead of a substring match avoids false positives on
            # benign filenames that happen to contain `..` (e.g. "foo..bar.yml").
            # Variants this layer does NOT catch — URL-encoded (`..%2Fpasswd`),
            # fullwidth (`\uff0e\uff0e\uff0fpasswd`), etc. — are intentionally
            # left to the authoritative layer-3 enforcement in
            # SchemaValidator.validate_inheritance_path, which resolves the
            # path and checks `relative_to(sandbox_root)`. Those variants
            # aren't interpreted as traversal by the filesystem, so they
            # resolve to benign (non-existent) filenames and fail safely.
            normalized = extends.replace("\\", "/")
            extends_parts = [p for p in normalized.split("/") if p]
            if ".." in extends_parts and not self._is_safe_parent_path(extends):
                raise PathTraversalError(extends)

            # Derive the sandbox root for layer-3 enforcement: the
            # ``packs/`` directory of the current pack. All packs live in
            # ``<module>/packs/<version>.yml`` layouts (monorepo or
            # installed) so the walk-up always finds a ``packs/`` parent.
            sandbox_root = pack_path
            while (
                sandbox_root.parent.name != "packs"
                and sandbox_root.parent != sandbox_root
            ):
                sandbox_root = sandbox_root.parent
            if sandbox_root.parent.name != "packs":
                # Unexpected layout — refuse to process rather than falling
                # back to a lax sandbox.
                raise PackValidationError(
                    str(pack_path),
                    [
                        f"Cannot derive sandbox root: pack is not inside a 'packs/' directory: {pack_path}"
                    ],
                )
            sandbox_root = sandbox_root.parent

            # Resolve parent pack path
            parent_path = SchemaValidator.validate_inheritance_path(
                extends, pack_path, sandbox_root
            )

            # Recursively load parent
            parent_data, parent_chain = self._resolve_inheritance(
                parent_path, visited_copy
            )

            # Merge parent into current (current overrides parent)
            merged = self._merge_packs(parent_data, current_data)

            # Combine inheritance chains
            inheritance_chain = parent_chain + inheritance_chain

            return merged, inheritance_chain

        return current_data, inheritance_chain

    def _is_safe_parent_path(self, extends: str) -> bool:
        """Check if extends path is a safe relative parent path.

        Allows ``../X.Y/lang.yml`` for going up to parent version, but not
        escaping the language packs directory entirely. This is a heuristic
        prefix check; the authoritative sandbox enforcement is performed by
        :meth:`SchemaValidator.validate_inheritance_path`, which resolves
        the path and verifies it stays within the sandbox root passed by
        the caller.

        Args:
            extends: Extends path from pack

        Returns:
            True if path is safe
        """
        # Allow one level up for version inheritance (e.g., ../3.10/es.yml)
        if extends.startswith("../") and extends.count("../") == 1:
            return True

        return False

    def _merge_packs(
        self,
        base: dict[str, Any],
        override: dict[str, Any],
    ) -> dict[str, Any]:
        """Merge two pack dictionaries (override takes precedence).

        Merges keywords and builtins from base and override. Override values
        replace base values for duplicate keys.

        Args:
            base: Base pack data (parent)
            override: Override pack data (child)

        Returns:
            Merged pack dictionary
        """
        merged = base.copy()

        # Merge keywords (override takes precedence)
        if "keywords" in base or "keywords" in override:
            base_keywords = base.get("keywords", {})
            override_keywords = override.get("keywords", {})
            merged["keywords"] = {**base_keywords, **override_keywords}

        # Merge builtins (override takes precedence)
        if "builtins" in base or "builtins" in override:
            base_builtins = base.get("builtins", {})
            override_builtins = override.get("builtins", {})
            merged["builtins"] = {**base_builtins, **override_builtins}

        # Merge exceptions (override takes precedence)
        if "exceptions" in base or "exceptions" in override:
            base_exceptions = base.get("exceptions", {})
            override_exceptions = override.get("exceptions", {})
            merged["exceptions"] = {**base_exceptions, **override_exceptions}

        # Merge implicit_params (override takes precedence)
        if "implicit_params" in base or "implicit_params" in override:
            base_reserved = base.get("implicit_params", {})
            override_reserved = override.get("implicit_params", {})
            merged["implicit_params"] = {**base_reserved, **override_reserved}

        # Merge members (override takes precedence) — CORE-1582
        if "members" in base or "members" in override:
            base_members = base.get("members", {})
            override_members = override.get("members", {})
            merged["members"] = {**base_members, **override_members}

        # Merge the vocabulary partition (override takes precedence) —
        # CORE-1396. Per-key override, exactly like every other section,
        # rather than whole-section replacement: that is the semantics the
        # pack chain has always had, and the ambiguity CORE-1782 is
        # settling for STYLE-GUIDE lists does not arise here because these
        # sections are mappings, not lists.
        #
        # In practice the vocabulary lives entirely in 3.10.yml — symbol
        # names and variable idiom do not change with the interpreter — so
        # the merge is a pass-through today. It is written out anyway so a
        # future version overlay inherits rather than silently drops.
        for section in ("symbols", "variable_conventions"):
            if section in base or section in override:
                merged[section] = {
                    **base.get(section, {}),
                    **override.get(section, {}),
                }

        # Merge the localized error messages (CORE-2630). A translation of
        # a message reworded in a later Python version is written into that
        # version's file, so the section often appears ONLY in an overlay
        # file; without this block the overlay's entries would be dropped.
        if "messages" in base or "messages" in override:
            merged["messages"] = self._merge_messages(
                base.get("messages"), override.get("messages")
            )

        # Override scalar fields
        for key in ["language", "target", "version", "extends", "metadata"]:
            if key in override:
                merged[key] = override[key]

        return merged

    @staticmethod
    def _merge_messages(base: Any, override: Any) -> Any:
        """Merge two ``messages`` sections: per implementation, per key.

        The override's entry replaces the base's entry for the same key. An
        entry is replaced whole, never field by field: its ``text`` and its
        ``src`` describe one English wording together.

        A side that is not a mapping is returned as it is, so the schema
        validation that follows reports it instead of the merge hiding it.

        Args:
            base: The parent file's section, or None when it has none.
            override: The child file's section, or None when it has none.

        Returns:
            The merged section.
        """
        if override is None:
            return base
        if base is None:
            return override
        if not isinstance(base, dict):
            return base
        if not isinstance(override, dict):
            return override
        merged: dict[Any, Any] = dict(base)
        for implementation, entries in override.items():
            if implementation not in merged or not isinstance(entries, dict):
                merged[implementation] = entries
            elif isinstance(merged[implementation], dict):
                merged[implementation] = {**merged[implementation], **entries}
            # A parent that is not a mapping (``cpython: null`` in the base)
            # stays, for the schema to reject; an overlay must not hide it.
        return merged

    def refresh_discovery(self) -> None:
        """Drop the pack-discovery cache, keeping already-loaded packs.

        Discovery is what goes stale when a pack is installed or removed
        mid-process; the packs already parsed into memory are still valid.
        Long-lived servers call this to pick up new packs without paying to
        re-parse the YAML for every pack already in use. Use
        :meth:`clear_cache` when pack *content* may have changed on disk, or
        when ``LEGESHER_PACKS_DIR`` changed: a pack loaded before this call
        is served as it was loaded.
        """
        self._discovered_packs = None

    def pack_version(self, language: str, target: str = "python") -> str | None:
        """The release number of the pack ``load`` would serve for ``language``.

        Read from the directory discovery names for the language now, the one
        ``load`` reads the tables from, without parsing any table, so a
        command can compare it cheaply. A pack ``load`` returned earlier
        keeps the release of the directory it came from, even after
        ``refresh_discovery``. ``None`` when no pack is discovered for the
        language or its ``__init__.py`` states no release number
        (``read_pack_version``).
        """
        pack_dir = self._discover_packs().get(f"{target}-{language}")
        return None if pack_dir is None else read_pack_version(pack_dir)

    def has_pack(self, language: str, target: str = "python") -> bool:
        """Whether a pack is discovered for ``language``, read or not."""
        return f"{target}-{language}" in self._discover_packs()

    def list_available_versions(self, target: str = "python") -> list[str]:
        """List the ``X.Y`` versions any discovered pack provides for *target*.

        The pack version index: the union of version-named pack files across
        every installed pack, so callers can derive the set of supported
        versions instead of hand-maintaining a parallel list. The generic
        ``default.yml`` is not a version and is excluded.

        Args:
            target: Target programming language (default: 'python')

        Returns:
            Version strings sorted numerically, e.g. ``['3.10', '3.13']``.

        Example:
            >>> loader = LanguagePackLoader()
            >>> loader.list_available_versions()
            ['3.10', '3.11', '3.12', '3.13', '3.14', '3.15']
        """
        versions: set[str] = set()
        for pack_key, pack_dir in self._discover_packs().items():
            if pack_key.startswith(f"{target}-"):
                versions.update(_tier_versions(pack_dir / "packs"))
        return sorted(versions, key=lambda v: _parse_xy(v) or (0, 0))

    def clear_cache(self) -> None:
        """Clear the pack cache and discovered packs.

        Thread-safe cache clearing using lru_cache.cache_clear().
        Also resets the discovered packs cache to force re-discovery.
        """
        self.load.cache_clear()
        self._discovered_packs = None

    def get_cache_stats(self) -> dict[str, Any]:
        """Get cache statistics.

        Returns:
            Dictionary with cache size and hit information from lru_cache
        """
        info = self.load.cache_info()
        return {
            "hits": info.hits,
            "misses": info.misses,
            "size": info.currsize,
            "maxsize": info.maxsize,
        }

    def list_available_languages(self, target: str = "python") -> list[tuple[str, str]]:
        """List all available language packs for a target language.

        Iterates over discovered packs.

        Note: This method performs filesystem operations (globbing, file I/O, YAML parsing)
        which can be expensive. Results are computed fresh on each call since language
        packs may be added/removed at runtime. For better performance in production,
        consider calling this method once at startup and caching the results.

        Args:
            target: Target programming language (default: 'python')

        Returns:
            List of (language_code, language_name) tuples

        Example:
            >>> loader = LanguagePackLoader()
            >>> loader.list_available_languages()
            [('es', 'Spanish'), ('ar', 'Arabic'), ('hi', 'Hindi')]
        """
        languages: list[tuple[str, str]] = []

        discovered = self._discover_packs()
        for pack_key, pack_dir in discovered.items():
            # Extract target and language from pack_key (e.g., "python-ar")
            if pack_key.startswith(f"{target}-"):
                lang_code = pack_key[len(target) + 1 :]

                # Try to read metadata from default.yml or any version file
                metadata_path = pack_dir / "packs" / "default.yml"
                if not metadata_path.exists():
                    # Try to find any version file for metadata
                    packs_dir = pack_dir / "packs"
                    if packs_dir.exists():
                        for pack_file in packs_dir.glob("*.yml"):
                            metadata_path = pack_file
                            break

                # Load language name from metadata
                lang_name = lang_code.upper()
                if (
                    metadata_path.exists()
                    and metadata_path.stat().st_size <= MAX_PACK_FILE_BYTES
                ):
                    try:
                        with open(metadata_path, encoding="utf-8") as f:
                            data = yaml.safe_load(f)
                            lang_name = data.get("metadata", {}).get("name", lang_name)
                    except (
                        OSError,
                        yaml.YAMLError,
                        KeyError,
                        TypeError,
                        AttributeError,
                    ):
                        # Silently fall back to default language name if metadata is missing or invalid
                        pass

                languages.append((lang_code, lang_name))

        return sorted(languages, key=lambda x: x[0])

    def __repr__(self) -> str:
        """String representation of loader."""
        info = self.load.cache_info()
        discovered_count = (
            len(self._discovered_packs) if self._discovered_packs is not None else 0
        )
        return (
            f"LanguagePackLoader(discovered_packs={discovered_count}, "
            f"cache_size={info.currsize}/{info.maxsize})"
        )
