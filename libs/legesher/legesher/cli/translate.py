"""Translate command for Legesher CLI.

This module implements the `legesher translate` command for translating
Python code between natural languages.

Example:
    $ legesher translate input.py --from es --to en --output output.py
    $ cat input.py | legesher translate --from es --to en
    $ legesher translate src/ --from es --to en --output translated/
"""

import io
import json
import shutil
import sys
import tokenize
from dataclasses import dataclass
from importlib.resources import files as resource_files
from pathlib import Path

import click

from legesher.fstring_fields import (
    READS_FSTRINGS_AS_ONE_STRING,
    note_lines,
    unread_pack_words,
)
from legesher.keyword_names import note_lines as keyword_name_lines
from legesher.pack_version_check import (
    project_mismatches,
    refusal_lines,
    refuses,
    uncertain_lines,
)
from legesher_core import TokenTranslator
from legesher_core.exceptions import TranslationError
from legesher_core.keyword_names import keyword_words_used_as_names
from legesher_core.round_trip import (
    Layer,
    colliding_names,
    compiles,
    term_kind,
    verify_round_trip,
)
from legesher_core.utils import normalize_newlines


def _load_languages_metadata() -> dict[str, dict]:
    """Load language metadata from legesher_i18n's languages.json."""
    try:
        languages_file = resource_files("legesher_i18n").joinpath("languages.json")
        data = json.loads(languages_file.read_text(encoding="utf-8"))
        return data.get("languages", {})
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ModuleNotFoundError):
        return {}


def _build_supported_languages_text() -> str:
    """Build formatted text listing all supported languages for help output."""
    langs = _load_languages_metadata()
    if not langs:
        return "    en  English\n    es  Spanish\n    ar  Arabic\n    hi  Hindi"
    lines = [
        f"    {code:4s}{info.get('name', code.upper())}"
        for code, info in sorted(langs.items())
        if isinstance(info, dict)
    ]
    return "\n".join(lines)


@dataclass
class _CollidingName:
    """A name in English source that reads as a pack word on the way back.

    ``name`` and ``reads_as`` are None when the line's names could not be
    paired with the returned line's; the places still locate it. ``places``
    holds every (line, column) the name stands at, both 1-based, in order.
    """

    name: str | None
    reads_as: str | None
    places: list[tuple[int, int]]

    @property
    def line(self) -> int:
        return self.places[0][0]

    @property
    def column(self) -> int:
        return self.places[0][1]

    @property
    def count(self) -> int:
        return len(self.places)


@dataclass
class _Collisions:
    """What one file's check found: the names, and whether the English that
    comes back still compiles. ``compiles`` is None when the source did not
    compile to begin with, so the trip back changed nothing about that."""

    names: list[_CollidingName]
    compiles: bool | None = True

    def __bool__(self) -> bool:
        return bool(self.names)


_BOM = "\ufeff"


def _names_by_line(source: str) -> dict[int, list[tokenize.TokenInfo]]:
    """The NAME tokens of ``source``, grouped by the line each starts on."""
    names: dict[int, list[tokenize.TokenInfo]] = {}
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.NAME:
                names.setdefault(token.start[0], []).append(token)
    except (tokenize.TokenError, SyntaxError):
        # Unfinished source: the names read so far are still the names.
        pass
    return names


class _CollisionCheck:
    """Finds the names in English source that come back from a language changed.

    A name spelled like one of the pack's words is left alone on the way out
    and read as that word on the way back (Swedish writes ``in`` as ``i``).
    The check runs that trip with the translator in use, so its answer
    follows the pack and the engine: a name collides when the forward step
    left it as written and the return step gave back another word.

    One instance serves a whole command: the reverse translator is built
    once, and the pack is loaded only for a file whose tokens cannot be
    paired one for one.
    """

    def __init__(self, translator: TokenTranslator, target_lang: str) -> None:
        self.translator = translator
        self.target_lang = target_lang
        self.back = translator.reverse()
        self._pack = None

    def find(self, source: str, translated: str) -> _Collisions:
        """The names of ``source`` that do not survive the trip, given the
        translation already made."""
        # The engine reads the file with its line endings normalized, and a
        # byte-order mark is not a column an editor counts.
        read = normalize_newlines(source).removeprefix(_BOM)
        forward = translated.removeprefix(_BOM)
        returned = self.back.translate_code(forward, self.target_lang, "en")
        assert isinstance(returned, str)
        if returned == read:
            return _Collisions([])

        found: dict[tuple[str | None, str], _CollidingName] = {}

        def record(
            name: str | None, reads_as: str | None, line: int, column: int
        ) -> None:
            key = (name, reads_as or f"line {line}")
            if key in found:
                found[key].places.append((line, column))
            else:
                found[key] = _CollidingName(name, reads_as, [(line, column)])

        # Translation swaps one token for one, so the three line up
        # (legesher_core.round_trip.colliding_names); where they do not, the
        # round-trip check's collision lines say where.
        names = colliding_names(read, forward, returned)
        if names is not None:
            for item in names:
                record(item.name, item.reads_as, item.line, item.column)
        else:
            self._find_by_line(read, forward, returned, record)
        if not found:
            return _Collisions([])
        still_compiles = compiles(returned) if compiles(read) else None
        return _Collisions(list(found.values()), compiles=still_compiles)

    def _find_by_line(self, read: str, forward: str, returned: str, record) -> None:
        """The fallback for tokens that do not pair up (CPython 3.10 and 3.11
        split a word that carries a combining mark): the lines the round-trip
        check puts in its collision layer, and the names that changed on them.
        """
        if self._pack is None:
            from legesher_i18n import LanguagePackLoader

            self._pack = LanguagePackLoader().load(
                self.target_lang,
                target="python",
                version=self.translator.python_version,
            )

        def hop(
            text: str, source_lang: str, through_lang: str, python_version: str
        ) -> tuple[str, bool]:
            # Both hops are already made.
            return (forward if source_lang == "en" else returned), False

        report = verify_round_trip(
            read,
            "en",
            self.target_lang,
            self.translator.python_version,
            translate=hop,
            pack=self._pack,
            max_divergences=read.count("\n") + 1,
        )
        before = _names_by_line(read)
        after = _names_by_line(returned)
        for divergence in report.divergences:
            if divergence.layer is not Layer.COLLISION:
                continue
            written = before.get(divergence.line, [])
            came_back = after.get(divergence.line, [])
            changed = (
                [(a, b) for a, b in zip(written, came_back) if a.string != b.string]
                if len(written) == len(came_back)
                else []
            )
            if not changed:
                record(None, None, divergence.line, divergence.offset or 1)
            for a, b in changed:
                record(a.string, b.string, a.start[0], a.start[1] + 1)


def _collision_warning(
    label: str, item: _CollidingName, translator: TokenTranslator, target_lang: str
) -> str:
    """One warning line for one colliding name."""
    language = _load_languages_metadata().get(target_lang, {}).get("name", target_lang)
    where = f"{label}:{item.line}:{item.column}"
    if item.name is None or item.reads_as is None:
        return (
            f"Warning: {where}: a name on this line is also a {language} word of "
            "the language pack, so it reads differently when translated back "
            "to English."
        )
    kind = {"keyword": "the keyword ", "builtin": "the built-in name "}.get(
        term_kind(item.reads_as, translator.mapper) or "", ""
    )
    places = "" if item.count == 1 else f" ({item.count} places)"
    return (
        f"Warning: {where}: the name '{item.name}' is also {language} for "
        f"{kind}'{item.reads_as}'{places}. Translated back to English it reads "
        f"as '{item.reads_as}'."
    )


def _report_collisions(
    collisions: _Collisions,
    translator: TokenTranslator,
    target_lang: str,
    label: str,
    fail_on_collision: bool,
    output: Path | None = None,
) -> None:
    """Print one warning per colliding name, what the trip back does to the
    file, and what to do about it."""
    if not collisions:
        return
    for item in collisions.names:
        click.echo(_collision_warning(label, item, translator, target_lang), err=True)
    if collisions.compiles is None:
        pass
    elif collisions.compiles:
        click.echo(
            f"  Translated back to English, {label} still compiles, but it no "
            "longer means the same.",
            err=True,
        )
    else:
        click.echo(f"  Translated back to English, {label} does not compile.", err=True)
    if fail_on_collision:
        kept = (
            f" The earlier {output} was left as it was."
            if output is not None and output.exists()
            else ""
        )
        click.echo(
            f"Error: {label}: not written (--fail-on-collision).{kept} Rename "
            "the name in the source.",
            err=True,
        )
    else:
        click.echo(
            "  Rename the name in the source to keep the two apart. "
            "--fail-on-collision stops here and writes nothing.",
            err=True,
        )


def _note_unread_fstring_words(
    translator: TokenTranslator,
    source: str,
    label: str,
    source_lang: str,
    target_lang: str,
) -> None:
    """Say which pack words inside f-string braces were left as written.

    Only CPython 3.10 and 3.11 have anything to say: there an f-string is
    one string token, so the code inside its braces is not localized
    (``legesher.fstring_fields``).
    """
    from_english = source_lang == "en"
    code = target_lang if from_english else source_lang
    language = _load_languages_metadata().get(code, {}).get("name", code)
    words = unread_pack_words(source, translator.mapper)
    for line in note_lines(words, label, language, from_english=from_english):
        click.echo(line, err=True)


def _note_keyword_names(
    source: str, translated: str, label: str, source_lang: str
) -> None:
    """Warn when the English written does not compile because the localized
    file uses a keyword's word as a name (CORE-3053)."""
    # A byte-order mark is not part of the code either text holds.
    readings = keyword_words_used_as_names(
        source.removeprefix("\ufeff"), translated.removeprefix("\ufeff")
    )
    if not readings:
        return
    language = _load_languages_metadata().get(source_lang, {}).get("name", source_lang)
    lines = keyword_name_lines(readings, label, language, prefix="Warning: ")
    if lines:
        lines.insert(-1, f"  The English written for {label} does not compile.")
    for line in lines:
        click.echo(line, err=True)


class _NothingTranslated(TranslationError):
    """``--full`` sent names and texts to the model and got none of them back."""


@dataclass(frozen=True)
class _ModelOutcome:
    """What the model did in one ``--full`` translation, for the summary line."""

    #: Appended to the summary line when some items were kept as written.
    note: str = ""
    #: Why they were kept, as the backend reported it.
    reasons: tuple[str, ...] = ()

    def echo_reasons(self) -> None:
        for reason in self.reasons:
            click.echo(f"  Reason: {reason}", err=True)


def _model_outcome(translator, label: str) -> _ModelOutcome:
    """Check what the model did in the ``--full`` translation just made.

    Raises :class:`_NothingTranslated` when it translated none of the names and
    texts it was sent and the identifier map translated none of the file's
    names (``TranslationCoverage.translated_nothing``): the result would be the
    keyword-only translation, and writing it under a success line is the
    failure this guards against. Otherwise returns the note for the
    summary line (empty when every item was translated) and the reasons to
    print after it.
    """
    coverage = translator.last_coverage
    reasons = tuple(translator.backend.take_failures())
    if not coverage.untranslated:
        return _ModelOutcome()
    if coverage.translated_nothing:
        because = "".join(f"\n  Reason: {reason}" for reason in reasons)
        sent = (
            "the 1 name or text"
            if coverage.requested == 1
            else f"the {coverage.requested} names and texts"
        )
        raise _NothingTranslated(
            f"--full translated none of {sent} it sent to the model from {label}, "
            f"so no translation was written.{because}"
        )
    return _ModelOutcome(
        note=_kept_note(coverage.untranslated, coverage.items), reasons=reasons
    )


def _kept_note(untranslated: int, items: int) -> str:
    return (
        f" ({untranslated} of {items} names and texts were not translated "
        "and are kept as written)"
    )


def _require_full_mode_siblings(translator, backend) -> None:
    """Refuse ``--full`` when an older legesher-core or legesher-i18n is installed.

    The check that a failed model call reads as a failure needs
    ``LLMTranslator.last_coverage`` (legesher-core) and
    ``ProviderBackendAdapter.take_failures`` (legesher-i18n, which also ships
    the style guides). An installer can keep an older sibling that the CLI's
    version floors still accept; with one, every model call can fail while the
    command reports success. Say so instead.
    """
    if hasattr(translator, "last_coverage") and callable(
        getattr(backend, "take_failures", None)
    ):
        return
    from importlib.metadata import PackageNotFoundError, version

    installed = []
    for name in ("legesher-core", "legesher-i18n"):
        try:
            installed.append(f"{name} {version(name)}")
        except PackageNotFoundError:
            installed.append(f"{name} (not installed)")
    click.echo(
        "Error: --full needs newer legesher-core and legesher-i18n than the ones "
        f"installed ({', '.join(installed)}).\n"
        "Upgrade both in the environment legesher runs from, for example:\n"
        "  pip install --upgrade legesher-core legesher-i18n",
        err=True,
    )
    sys.exit(1)


def _create_llm_backend(
    llm_backend: str,
    llm_base_url: str | None,
    llm_model: str | None = None,
):
    """Create an LLM backend based on CLI options.

    Args:
        llm_backend: Backend name (anthropic, cohere-aya, openai-compat)
        llm_base_url: Optional base URL for openai-compat backend
        llm_model: Optional model name. Applies to every backend — each
            provider takes a ``model`` argument, and pinning the CLI to each
            provider's default made otherwise-reachable models unreachable
            (e.g. ``tiny-aya-global``, the only Cohere-hosted model that
            covers Amharic).

    Returns:
        TextTranslationBackend instance
    """
    from legesher_i18n.api import TranslationCoordinator
    from legesher_i18n.api.backends import ProviderBackendAdapter

    # Every provider accepts ``model``; only pass it when the caller asked,
    # so each provider keeps its own default otherwise.
    kwargs: dict[str, str] = {}
    if llm_model:
        kwargs["model"] = llm_model

    if llm_backend == "anthropic":
        from legesher_i18n.api.providers import AnthropicProvider

        coordinator = TranslationCoordinator(providers=[AnthropicProvider(**kwargs)])
    elif llm_backend == "cohere-aya":
        from legesher_i18n.api.providers import CohereAyaProvider

        coordinator = TranslationCoordinator(providers=[CohereAyaProvider(**kwargs)])
    elif llm_backend == "openai-compat":
        from legesher_i18n.api.providers import OpenAICompatProvider

        if llm_base_url:
            kwargs["base_url"] = llm_base_url
        coordinator = TranslationCoordinator(providers=[OpenAICompatProvider(**kwargs)])
    else:
        raise click.BadParameter(
            f"Unknown LLM backend: {llm_backend}. "
            "Supported: anthropic, cohere-aya, openai-compat"
        )

    # Map CLI names (hyphenated) to provider .name attributes (underscored)
    provider_name_map = {
        "anthropic": "anthropic",
        "cohere-aya": "cohere_aya",
        "openai-compat": "openai_compat",
    }
    preferred = provider_name_map.get(llm_backend, llm_backend)
    return ProviderBackendAdapter(coordinator, preferred_provider=preferred)


@click.command(epilog="\b\nSupported Languages:\n" + _build_supported_languages_text())
@click.argument("input", type=click.Path(exists=True), required=False)
@click.option(
    "--from",
    "source_lang",
    default="en",
    help="Source language code (default: en)",
    show_default=True,
)
@click.option(
    "--to",
    "target_lang",
    required=True,
    help="Target language code (required)",
)
@click.option(
    "--output",
    type=click.Path(),
    help="Output file or directory path",
)
@click.option(
    "--full",
    is_flag=True,
    default=False,
    help="Enable full LLM translation (identifiers, comments, strings, docstrings)",
)
@click.option(
    "--llm-backend",
    type=click.Choice(["anthropic", "cohere-aya", "openai-compat"]),
    default="anthropic",
    help="LLM backend for --full translation",
    show_default=True,
)
@click.option(
    "--llm-base-url",
    type=str,
    default=None,
    help="Base URL for openai-compat backend (e.g., http://localhost:8000)",
)
@click.option(
    "--llm-model",
    type=str,
    default=None,
    help=(
        "Model name; applies to any backend. Defaults to the backend's own "
        "default. e.g. tiny-aya-global (cohere-aya — the only Cohere-hosted "
        "model covering Amharic), aya:latest (openai-compat)"
    ),
)
@click.option(
    "--identifier-map",
    type=click.Path(),
    default=None,
    help="Path to load/save identifier map (default: .legesher/identifier_map.json)",
)
@click.option(
    "--no-identifier-map",
    is_flag=True,
    default=False,
    help="Disable identifier map (for translating unrelated files independently)",
)
@click.option(
    "--checkpoint",
    type=click.Path(),
    default=None,
    help="Path to checkpoint file for resuming batch jobs (plain text, one path per line)",
)
@click.option(
    "--fail-on-collision",
    is_flag=True,
    default=False,
    help=(
        "Exit with an error, and write nothing for that file, when a name in "
        "English source is also a word of the target language pack. Without "
        "this the command warns and still writes the translation. Not used "
        "with --full or when translating to English. A file that a "
        "--checkpoint already lists is skipped and not checked again."
    ),
)
def translate(
    input: str | None,
    source_lang: str,
    target_lang: str,
    output: str | None,
    full: bool,
    llm_backend: str,
    llm_base_url: str | None,
    llm_model: str | None,
    identifier_map: str | None,
    no_identifier_map: bool,
    checkpoint: str | None,
    fail_on_collision: bool,
):
    """Translate Python code between natural languages.

    Legesher translates Python keywords and built-ins while preserving
    variable names, function names, and the semantic meaning of your code.

    \b
    Arguments:
        INPUT   File or directory to translate (omit or use '-' for stdin)

    \b
    Examples:
        # Translate a single file
        $ legesher translate input.py --from es --to en --output output.py

        # Translate from stdin to stdout
        $ cat input.py | legesher translate --from es --to en
        $ echo "definir foo(): retornar 42" | legesher translate --from es --to en

        # Translate a directory recursively
        $ legesher translate src/ --from es --to en --output translated/

        # Full LLM translation (identifiers, comments, strings)
        $ legesher translate src/ --to es --full --llm-backend anthropic

        # Full translation with local model
        $ legesher translate src/ --to ur --full --llm-backend openai-compat \\
            --llm-base-url http://localhost:8000

        # Resume interrupted batch with identifier map
        $ legesher translate src/ --to zh --full \\
            --identifier-map .legesher/identifier_map.json \\
            --checkpoint .legesher/checkpoint.txt
    """
    # A project written with another release of a pack's words is neither
    # read nor written with the installed ones (CORE-1893); off until
    # legesher migrate exists.
    found, config_path = project_mismatches([source_lang, target_lang])
    for line in uncertain_lines(found, config_path, prefix="legesher: "):
        click.echo(line, err=True)
    if refuses(found):
        for line in refusal_lines(
            found, config_path, prefix="legesher: ", outcome="nothing was translated"
        ):
            click.echo(line, err=True)
        sys.exit(1)

    failed_files = 0
    wrote_files = True
    try:
        # Load translator based on translation direction and mode
        if full:
            # Full LLM translation requires English source (tree-sitter parses English grammar)
            if source_lang != "en":
                click.echo(
                    f"Error: --full mode requires English source (--from en). "
                    f"Got --from {source_lang}. Translate to English first, "
                    f"then use --full to translate to {target_lang}.",
                    err=True,
                )
                sys.exit(1)
            backend = _create_llm_backend(llm_backend, llm_base_url, llm_model)

            from legesher_core import create_translator

            # Load keyword/builtin maps via TokenTranslator (uses the working pack loader)
            base_translator = TokenTranslator.from_language_pack(target_lang)

            # Load identifier map for cross-file consistency
            # Default to .legesher/identifier_map.json unless --no-identifier-map
            id_map = None
            if not no_identifier_map:
                if identifier_map is None:
                    identifier_map = ".legesher/identifier_map.json"
                from legesher_core.tree_sitter.identifier_map import IdentifierMap

                id_map = IdentifierMap.load_or_create(Path(identifier_map))

            translator = create_translator(
                "python",
                keyword_map=base_translator.mapper.keyword_map,
                builtin_map=base_translator.mapper.builtin_map,
                backend=backend,
            )

            _require_full_mode_siblings(translator, backend)

            # Inject identifier map for cross-file consistency
            if id_map is not None:
                translator.identifier_map = id_map

            click.echo(
                f"Full translation mode: {llm_backend} backend, "
                f"{source_lang} → {target_lang}",
                err=True,
            )
        elif source_lang == "en":
            # Standard keyword-only translation
            translator = TokenTranslator.from_language_pack(target_lang)
        else:
            # Translating from non-English to English (or another language)
            source_translator = TokenTranslator.from_language_pack(source_lang)
            if target_lang == "en":
                translator = source_translator.reverse()
            else:
                raise NotImplementedError(
                    f"Direct translation from {source_lang} to {target_lang} "
                    "is not yet supported. Please translate to English first, "
                    "then to the target language."
                )

        # A name in English source that is also a word of the target pack
        # does not survive the trip back. Only keyword-and-builtin translation
        # from English can be checked this way: --full renames identifiers,
        # and a native file read back gives the same native text again.
        collision_check = (
            _CollisionCheck(translator, target_lang)
            if not full and source_lang == "en" and target_lang != "en"
            else None
        )

        # Code inside f-string braces is not localized before Python 3.12;
        # those interpreters say which pack words were left as written.
        note_fstrings = not full and READS_FSTRINGS_AS_ONE_STRING

        # A localized file read back to English that uses a keyword's word
        # as a name gives English that does not compile; say which word.
        note_keyword_names = not full and source_lang != "en" and target_lang == "en"

        # Determine input mode
        if input is None or input == "-":
            # Stdin mode
            _handle_stdin(
                translator,
                source_lang,
                target_lang,
                output,
                collision_check=collision_check,
                note_fstrings=note_fstrings,
                note_keyword_names=note_keyword_names,
                fail_on_collision=fail_on_collision,
                full_mode=full,
            )
        elif Path(input).is_file():
            # Single file mode
            _handle_file(
                translator,
                input,
                source_lang,
                target_lang,
                output,
                collision_check=collision_check,
                note_fstrings=note_fstrings,
                note_keyword_names=note_keyword_names,
                fail_on_collision=fail_on_collision,
                full_mode=full,
            )
        elif Path(input).is_dir():
            # Directory mode
            wrote_files, failed_files = _handle_directory(
                translator,
                input,
                source_lang,
                target_lang,
                output,
                checkpoint_path=checkpoint,
                collision_check=collision_check,
                note_fstrings=note_fstrings,
                note_keyword_names=note_keyword_names,
                fail_on_collision=fail_on_collision,
                full_mode=full,
            )
        else:
            click.echo(f"Error: Invalid input: {input}", err=True)
            sys.exit(1)

        # Save identifier map after translation (if using --full + --identifier-map).
        # A directory run with a failed file saves it first, so the names
        # chosen for the files it did write are kept for the next run; a run
        # that wrote no file leaves the map as it was.
        if (
            full
            and wrote_files
            and identifier_map
            and hasattr(translator, "identifier_map")
        ):
            translator.identifier_map.save(Path(identifier_map))
            click.echo(
                f"Saved identifier map: {len(translator.identifier_map)} identifiers "
                f"→ {identifier_map}",
                err=True,
            )
        if failed_files:
            sys.exit(1)

    except KeyError:
        # Language not supported
        available = _get_available_languages()
        click.echo(f"Error: Language '{target_lang}' not supported.", err=True)
        click.echo(f"Available languages: {', '.join(available)}", err=True)
        sys.exit(1)
    except TranslationError as e:
        click.echo(f"Translation error: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"Unexpected error: {e}", err=True)
        sys.exit(1)


def _handle_stdin(
    translator: TokenTranslator,
    source_lang: str,
    target_lang: str,
    output: str | None,
    collision_check: _CollisionCheck | None = None,
    note_fstrings: bool = False,
    note_keyword_names: bool = False,
    fail_on_collision: bool = False,
    full_mode: bool = False,
):
    """Handle translation from stdin.

    Args:
        translator: Initialized TokenTranslator instance
        source_lang: Source language code
        target_lang: Target language code
        output: Optional output file path
        full_mode: The translator is ``--full``'s; check what the model did

    Raises:
        TranslationError: If translation fails, or ``--full`` translated nothing
    """
    # Read from stdin
    source_code = sys.stdin.read()

    if not source_code.strip():
        click.echo("Error: No input received from stdin", err=True)
        sys.exit(1)

    # Translate
    translated_code = translator.translate_code(source_code, source_lang, target_lang)
    outcome = _model_outcome(translator, "<stdin>") if full_mode else _ModelOutcome()

    if note_fstrings:
        _note_unread_fstring_words(
            translator, source_code, "<stdin>", source_lang, target_lang
        )
    if note_keyword_names:
        _note_keyword_names(source_code, translated_code, "<stdin>", source_lang)

    if collision_check is not None:
        collisions = collision_check.find(source_code, translated_code)
        _report_collisions(
            collisions,
            translator,
            target_lang,
            "<stdin>",
            fail_on_collision,
            Path(output) if output else None,
        )
        if collisions and fail_on_collision:
            sys.exit(1)

    # Output
    if output:
        # Write to file
        output_file = Path(output)

        # Create parent directory if needed
        output_file.parent.mkdir(parents=True, exist_ok=True)

        output_file.write_text(translated_code, encoding="utf-8")
        click.echo(f"✓ Translated to {output}{outcome.note}")
    else:
        # Write to stdout
        sys.stdout.write(translated_code)
        if outcome.note:
            click.echo(f"Translated{outcome.note}", err=True)
    outcome.echo_reasons()


def _handle_file(
    translator: TokenTranslator,
    input_path: str,
    source_lang: str,
    target_lang: str,
    output_path: str | None,
    collision_check: _CollisionCheck | None = None,
    note_fstrings: bool = False,
    note_keyword_names: bool = False,
    fail_on_collision: bool = False,
    full_mode: bool = False,
):
    """Handle single file translation.

    Args:
        translator: Initialized TokenTranslator instance
        input_path: Input file path
        source_lang: Source language code
        target_lang: Target language code
        output_path: Optional output file path
        full_mode: The translator is ``--full``'s; check what the model did

    Raises:
        TranslationError: If translation fails, or ``--full`` translated nothing
    """
    input_file = Path(input_path)

    # Read source
    try:
        source_code = input_file.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        click.echo(
            f"Error: Could not read {input_path} as UTF-8. "
            "Ensure the file is text-encoded.",
            err=True,
        )
        sys.exit(1)

    # Translate
    translated_code = translator.translate_code(source_code, source_lang, target_lang)
    outcome = _model_outcome(translator, input_path) if full_mode else _ModelOutcome()

    if note_fstrings:
        _note_unread_fstring_words(
            translator, source_code, input_path, source_lang, target_lang
        )
    if note_keyword_names:
        _note_keyword_names(source_code, translated_code, input_path, source_lang)

    if collision_check is not None:
        collisions = collision_check.find(source_code, translated_code)
        _report_collisions(
            collisions,
            translator,
            target_lang,
            input_path,
            fail_on_collision,
            Path(output_path) if output_path else None,
        )
        if collisions and fail_on_collision:
            sys.exit(1)

    # Determine output
    if output_path is None:
        # Write to stdout
        sys.stdout.write(translated_code)
        if outcome.note:
            click.echo(f"Translated {input_path}{outcome.note}", err=True)
        outcome.echo_reasons()
    else:
        output_file = Path(output_path)

        # Create parent directory if needed
        output_file.parent.mkdir(parents=True, exist_ok=True)

        # Write translated code
        try:
            output_file.write_text(translated_code, encoding="utf-8")
        except PermissionError:
            click.echo(f"Error: Permission denied writing to {output_path}", err=True)
            sys.exit(1)

        # Preserve file permissions (executable bit, etc.)
        try:
            shutil.copymode(input_file, output_file)
        except Exception:
            # If permission copying fails, continue anyway
            # (e.g., on Windows or with different filesystems)
            pass

        click.echo(f"✓ Translated {input_path} → {output_path}{outcome.note}")
        outcome.echo_reasons()


def _handle_directory(
    translator: TokenTranslator,
    input_dir: str,
    source_lang: str,
    target_lang: str,
    output_dir: str | None,
    checkpoint_path: str | None = None,
    collision_check: _CollisionCheck | None = None,
    note_fstrings: bool = False,
    note_keyword_names: bool = False,
    fail_on_collision: bool = False,
    full_mode: bool = False,
) -> tuple[bool, int]:
    """Handle recursive directory translation.

    Args:
        translator: Initialized TokenTranslator instance
        input_dir: Input directory path
        source_lang: Source language code
        target_lang: Target language code
        output_dir: Optional output directory path
        full_mode: The translator is ``--full``'s; a file fails when the
            model translated none of what it was sent and the identifier map
            translated none of its names, and the summary counts what was left
            as written

    Returns:
        Whether any file was written, and how many files failed. The caller
        saves the identifier map when a file was written, then exits 1 when
        any failed.
    """
    input_path = Path(input_dir)

    # Find all .py files recursively
    py_files = list(input_path.rglob("*.py"))

    if not py_files:
        click.echo(f"Warning: No .py files found in {input_dir}")
        return False, 0

    # Determine output directory
    if output_dir is None:
        # Create parallel directory with _translated suffix
        output_path = Path(f"{input_dir}_translated")
    else:
        output_path = Path(output_dir)

    # Create output directory
    output_path.mkdir(parents=True, exist_ok=True)

    # Load checkpoint (completed files to skip)
    completed_files: set[str] = set()
    if checkpoint_path and Path(checkpoint_path).exists():
        completed_files = set(
            Path(checkpoint_path).read_text(encoding="utf-8").strip().splitlines()
        )
        if completed_files:
            click.echo(
                f"Resuming: {len(completed_files)} files already completed",
                err=True,
            )

    # Translate each file
    success_count = 0
    error_count = 0
    skipped_count = 0
    # --full: the names and texts of the files that were written, and those the
    # model left as written.
    items_total = 0
    untranslated_total = 0

    for i, py_file in enumerate(py_files, 1):
        # Calculate relative path
        rel_path = py_file.relative_to(input_path)
        output_file = output_path / rel_path

        # Skip if already completed (checkpoint resume)
        if str(rel_path) in completed_files:
            skipped_count += 1
            continue

        # Create output directory for this file
        output_file.parent.mkdir(parents=True, exist_ok=True)

        # Show progress
        click.echo(f"[{i}/{len(py_files)}] Translating {rel_path}...", nl=False)

        try:
            # Read source
            source_code = py_file.read_text(encoding="utf-8")

            # Translate
            translated_code = translator.translate_code(
                source_code, source_lang, target_lang
            )
            outcome = (
                _model_outcome(translator, str(rel_path))
                if full_mode
                else _ModelOutcome()
            )

            collisions = (
                collision_check.find(source_code, translated_code)
                if collision_check is not None
                else _Collisions([])
            )
            if collisions and fail_on_collision:
                click.echo(" ✗")
                _report_collisions(
                    collisions,
                    translator,
                    target_lang,
                    str(py_file),
                    True,
                    output_file,
                )
                error_count += 1
                continue

            # Write output
            output_file.write_text(translated_code, encoding="utf-8")

            # Preserve permissions
            try:
                shutil.copymode(py_file, output_file)
            except Exception:
                # If permission copying fails, continue anyway
                pass

            click.echo(f" ✓{outcome.note}")
            outcome.echo_reasons()
            success_count += 1
            if full_mode:
                coverage = translator.last_coverage
                items_total += coverage.items
                untranslated_total += coverage.untranslated
            if note_fstrings:
                _note_unread_fstring_words(
                    translator, source_code, str(py_file), source_lang, target_lang
                )
            if note_keyword_names:
                _note_keyword_names(
                    source_code, translated_code, str(py_file), source_lang
                )
            _report_collisions(collisions, translator, target_lang, str(py_file), False)

            # Save checkpoint after each successful file
            if checkpoint_path:
                with open(checkpoint_path, "a", encoding="utf-8") as cp:
                    cp.write(str(rel_path) + "\n")

        except UnicodeDecodeError:
            click.echo(" ✗ Error: Could not decode as UTF-8", err=True)
            error_count += 1
            continue
        except TranslationError as e:
            click.echo(f" ✗ Error: {e}", err=True)
            error_count += 1
            continue
        except Exception as e:
            click.echo(f" ✗ Unexpected error: {e}", err=True)
            error_count += 1
            continue

    # Summary. The check mark is for a run with no failed file.
    total = len(py_files)
    mark = "✗" if error_count else "✓"
    kept = _kept_note(untranslated_total, items_total) if untranslated_total else ""
    click.echo(f"\n{mark} Translated {success_count}/{total} files{kept}")
    if skipped_count > 0:
        click.echo(f"  Skipped {skipped_count} (already completed)")
    if error_count > 0:
        click.echo(f"✗ {error_count} files failed", err=True)
    return success_count > 0, error_count


def _get_available_languages() -> list[str]:
    """Get list of available language codes.

    Returns:
        List of available language codes (e.g., ['en', 'es', 'ar'])
    """
    try:
        # Try to get from TokenTranslator if available
        return TokenTranslator.list_available_languages()
    except AttributeError:
        # Fallback to languages.json metadata
        langs = _load_languages_metadata()
        if langs:
            return sorted(langs.keys())
        return ["en", "es", "ar", "hi"]
