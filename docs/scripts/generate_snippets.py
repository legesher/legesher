"""Generate localized snippet artifacts for the docs site.

Reads English Python snippets from docs/snippets/*.py, translates each into
all shipped pack languages, and categorizes every token so the site can emit
highlighted HTML without any grammar. Mirrors the engine's context-free
substitution: NAME tokens only, priority except*-compound > keyword >
builtin (incl. exceptions) > implicit param > identifier glossary; everything
else passes through.

Outputs under --out: snippet-langs.json and legesher-snippets.css (language
picker + display CSS), snippets/<slug>.json (localized variants with spans
plus the per-snippet identifier glossaries applied from
docs/snippets/identifiers/<lang>.yml), highlight-terms/<lang>.json
(per-language token sets driving the playground's localized syntax
highlighting), onboarding/<slug>.json (the onboarding page's three examples
from docs/snippets/onboarding/, with no identifier glossary, plus any Pro
views saved under docs/snippets/onboarding/pro/), stories/<id>.json (the
What's New pages' feature stories, read from docs/stories/ by default; see
stories.py), and tutorials/<slug>.json (the tutorials' programs, each written
in one language, read from docs/tutorials/ by default; see tutorials.py).
"""

from __future__ import annotations

import io
import sys
import tokenize
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "libs" / "i18n"))

from legesher_i18n.language_registry import (  # noqa: E402
    LANGUAGE_METADATA,
    get_active_language_codes,
)
from legesher_i18n.pack_loader import LanguagePackLoader  # noqa: E402

PACK_VERSION_DEFAULT = "3.12"

# FSTRING_START/MIDDLE/END exist only on Python 3.12+ (PEP 701); on older
# interpreters f-strings tokenize as a single STRING, so those members are
# simply absent. Build the map with getattr so the module imports on 3.10+
# (the docs build machine's python3 may lag the workspace's 3.13).
_TOKEN_CATEGORIES = {
    tok_type: category
    for tok_type, category in (
        (tokenize.STRING, "string"),
        (getattr(tokenize, "FSTRING_START", None), "string"),
        (getattr(tokenize, "FSTRING_MIDDLE", None), "string"),
        (getattr(tokenize, "FSTRING_END", None), "string"),
        (tokenize.COMMENT, "comment"),
        (tokenize.NUMBER, "number"),
    )
    if tok_type is not None
}


def _pascal_case_exceptions(exceptions: dict[str, str]) -> dict[str, str]:
    """Map lowercase exception keys to their real Python spellings.

    The loader stores exception keys lowercase; real source spells them like
    ValueError. Resolve the canonical spelling from builtins so lookups match
    NAME tokens exactly. Identity entries (value == lowercase key, e.g. the en
    pack's ``typeerror: typeerror``) mean "untranslated", so the display value
    is canonicalized too — variants must render real Python spellings.
    """
    import builtins as py_builtins

    canonical = {name.lower(): name for name in dir(py_builtins)}
    return {
        canonical.get(k, k): (canonical.get(v, v) if v == k else v)
        for k, v in exceptions.items()
    }


def load_packs(version: str = PACK_VERSION_DEFAULT) -> dict[str, dict]:
    loader = LanguagePackLoader()
    bundles: dict[str, dict] = {}
    for code in get_active_language_codes():
        pack = loader.load(code, "python", version)
        meta = LANGUAGE_METADATA[code]
        bundles[code] = {
            "keywords": dict(pack.keywords),
            "builtins": dict(pack.builtins),
            "exceptions_pascal": _pascal_case_exceptions(dict(pack.exceptions)),
            "reserved": dict(pack.implicit_params),
            "rtl": meta["rtl"],
            "native": meta["native"],
            "name": meta["name"],
        }
    return bundles


def categorize_tokens(
    source: str, bundle: dict, identifiers: dict[str, str] | None = None
) -> list[tuple[str, str]]:
    spans: list[tuple[str, str]] = []
    lines = source.splitlines(keepends=True)

    def slice_between(start: tuple[int, int], end: tuple[int, int]) -> str:
        (srow, scol), (erow, ecol) = start, end
        if srow == erow:
            return lines[srow - 1][scol:ecol] if srow - 1 < len(lines) else ""
        text = lines[srow - 1][scol:]
        for row in range(srow, erow - 1):
            text += lines[row]
        if erow - 1 < len(lines):
            text += lines[erow - 1][:ecol]
        return text

    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    cursor = (1, 0)
    skip_next_op_star = False
    for i, tok in enumerate(tokens):
        if tok.type in (tokenize.ENCODING, tokenize.ENDMARKER):
            continue
        gap = slice_between(cursor, tok.start)
        if gap:
            spans.append((gap, "plain"))
        cursor = tok.end

        if skip_next_op_star and tok.type == tokenize.OP and tok.string == "*":
            skip_next_op_star = False
            continue  # consumed by the except* compound span

        if tok.type == tokenize.NAME:
            name = tok.string
            nxt = tokens[i + 1] if i + 1 < len(tokens) else None
            compound = name + "*"
            if (
                compound in bundle["keywords"]
                and nxt is not None
                and nxt.type == tokenize.OP
                and nxt.string == "*"
                and nxt.start == tok.end
            ):
                spans.append((bundle["keywords"][compound], "keyword"))
                skip_next_op_star = True
            elif name in bundle["keywords"]:
                spans.append((bundle["keywords"][name], "keyword"))
            elif name in bundle["exceptions_pascal"]:
                spans.append((bundle["exceptions_pascal"][name], "exception"))
            elif name in bundle["builtins"]:
                spans.append((bundle["builtins"][name], "builtin"))
            elif name in bundle["reserved"]:
                spans.append((bundle["reserved"][name], "reserved"))
            elif identifiers and name in identifiers:
                # Per-snippet identifier glossary (CORE-1696): display-layer
                # localization of sample identifiers; canonical stays English.
                spans.append((identifiers[name], "plain"))
            else:
                spans.append((tok.string, "plain"))
        else:
            spans.append((tok.string, _TOKEN_CATEGORIES.get(tok.type, "plain")))
    return spans


import argparse  # noqa: E402
import ast  # noqa: E402
import json  # noqa: E402
import unicodedata  # noqa: E402


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _highlight_terms(bundles: dict[str, dict]) -> dict:
    """Per-language token sets for the playground's localized highlighter.

    'k' colors like English keywords, 'a' like English True/False (bool tag),
    'b' like English builtin/exception call names. None is omitted on purpose:
    the default English style leaves it unstyled, so parity means no
    decoration. 's' names the language's def/class keywords so the client can
    mirror lezer-python's structural inference (definition-name coloring).
    Values are NFC so the client can match normalized words.
    """
    terms = {}
    for code, bundle in bundles.items():
        keywords = bundle["keywords"]
        atoms = {_nfc(keywords[k]) for k in ("True", "False") if k in keywords}
        skip = set(atoms)
        if "None" in keywords:
            skip.add(_nfc(keywords["None"]))
        kws = set()
        for value in keywords.values():
            word = _nfc(value)
            if word.endswith("*"):  # except* compound: match the word part
                word = word[:-1]
            if word not in skip:
                kws.add(word)
        builtins = {_nfc(v) for v in bundle["builtins"].values()} | {
            _nfc(v) for v in bundle["exceptions_pascal"].values()
        }
        structure = {
            key: _nfc(keywords[key]) for key in ("def", "class") if key in keywords
        }
        terms[code] = {
            "k": sorted(kws),
            "a": sorted(atoms),
            "b": sorted(builtins - kws),
            "s": structure,
        }
    return terms


def _css(langs: list[str]) -> str:
    rules = [
        ".lg-code pre[data-lang]{display:none}",
        '.lg-code pre[data-lang="en"]{display:block}',
    ]
    for code in langs:
        if code == "en":
            continue
        rules.append(
            f'html[data-snippet-lang="{code}"] .lg-code pre[data-lang]{{display:none}}\n'
            f'html[data-snippet-lang="{code}"] .lg-code pre[data-lang="{code}"]{{display:block}}'
        )
    return "\n".join(rules) + "\n"


def load_identifier_glossaries(
    snippets_dir: Path,
) -> dict[str, dict[str, dict[str, str]]]:
    """Read identifiers/<lang>.yml → {lang: {snippet: {english: localized}}}.

    A display/generation layer for sample identifiers (CORE-1696): canonical
    sources stay English; languages without a glossary (or entry) fall back
    to English identifiers. Everything is NFC-normalized on the way in.
    """
    import yaml

    glossaries: dict[str, dict[str, dict[str, str]]] = {}
    glossary_dir = snippets_dir / "identifiers"
    if not glossary_dir.is_dir():
        return glossaries
    for path in sorted(glossary_dir.glob("*.yml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        glossaries[path.stem] = {
            slug: {_nfc(str(k)): _nfc(str(v)) for k, v in (entries or {}).items()}
            for slug, entries in data.items()
        }
    return glossaries


def _validate_glossary(
    lang: str, slug: str, mapping: dict[str, str], bundle: dict
) -> None:
    """Refuse glossary words that collide with the language's pack tokens.

    A localized identifier equal to a localized keyword/builtin would be
    mis-translated by the engine's lang→en pass (and mis-highlighted), so it
    is a data error, caught at generation time.
    """
    taken: dict[str, str] = {}
    for category in ("keywords", "builtins", "exceptions_pascal", "reserved"):
        for value in bundle[category].values():
            taken.setdefault(_nfc(value), category)
    for english, localized in mapping.items():
        if localized in taken:
            print(
                f"error: identifiers/{lang}.yml {slug}.{english}: '{localized}' collides "
                f"with a pack {taken[localized]} token",
                file=sys.stderr,
            )
            raise SystemExit(1)
        if not localized.isidentifier():
            print(
                f"error: identifiers/{lang}.yml {slug}.{english}: '{localized}' is not a "
                "valid Python identifier",
                file=sys.stderr,
            )
            raise SystemExit(1)
    if len(set(mapping.values())) != len(mapping):
        print(
            f"error: identifiers/{lang}.yml {slug}: duplicate localized identifiers break "
            "the bidirectional swap",
            file=sys.stderr,
        )
        raise SystemExit(1)


def emit_artifacts(
    snippets_dir: Path,
    out_dir: Path,
    version: str = PACK_VERSION_DEFAULT,
    stories_dir: Path | None = None,
    tutorials_dir: Path | None = None,
) -> None:
    bundles = load_packs(version)
    glossaries = load_identifier_glossaries(snippets_dir)
    (out_dir / "snippets").mkdir(parents=True, exist_ok=True)

    ordered = ["en"] + sorted(c for c in bundles if c != "en")
    langs_meta = [
        {
            "code": c,
            "native": bundles[c]["native"],
            "name": bundles[c]["name"],
            "rtl": bundles[c]["rtl"],
        }
        for c in ordered
    ]
    (out_dir / "snippet-langs.json").write_text(
        json.dumps(langs_meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    (out_dir / "legesher-snippets.css").write_text(_css(ordered), encoding="utf-8")
    # One file per language so the playground can lazy-load the selected
    # language's terms as a small chunk instead of bundling all packs.
    hl_dir = out_dir / "highlight-terms"
    hl_dir.mkdir(parents=True, exist_ok=True)
    for code, payload in _highlight_terms(bundles).items():
        (hl_dir / f"{code}.json").write_text(
            json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    for src_file in sorted(snippets_dir.glob("*.py")):
        source = src_file.read_text(encoding="utf-8")
        try:
            ast.parse(source)
        except SyntaxError as exc:
            print(
                f"error: {src_file.name} is not valid English Python: {exc}",
                file=sys.stderr,
            )
            raise SystemExit(1)
        slug = src_file.stem
        identifiers = {
            lang: per_snippet[slug]
            for lang, per_snippet in glossaries.items()
            if per_snippet.get(slug)
        }
        variants = {}
        for code in ordered:
            mapping = identifiers.get(code)
            if mapping:
                _validate_glossary(code, slug, mapping, bundles[code])
            spans = categorize_tokens(source, bundles[code], mapping)
            variants[code] = {
                "code": "".join(t for t, _ in spans),
                "spans": [[t, c] for t, c in spans],
                "rtl": bundles[code]["rtl"],
            }
        payload = {"slug": slug, "variants": variants, "identifiers": identifiers}
        (out_dir / "snippets" / f"{src_file.stem}.json").write_text(
            json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    emit_onboarding(snippets_dir, out_dir, bundles, ordered, version)

    if stories_dir is not None:
        from stories import StoryError, emit_stories  # stories imports this module

        try:
            emit_stories(stories_dir, out_dir, bundles)
        except StoryError as exc:
            print(f"error: {exc}", file=sys.stderr)
            raise SystemExit(1)

    if tutorials_dir is not None:
        # tutorials imports this module, so it is imported only here.
        from tutorials import TutorialError, emit_tutorials

        try:
            emit_tutorials(tutorials_dir, out_dir, bundles, version)
        except TutorialError as exc:
            print(f"error: {exc}", file=sys.stderr)
            raise SystemExit(1)


# The onboarding page's playground shows its own copies of three samples, in
# docs/snippets/onboarding/: the same programs as the docs samples, plus a
# comment and docstrings, so that its Community and Pro views differ. They
# live in a subdirectory so the samples every other page shows are unchanged.
ONBOARDING_DIR = "onboarding"

# Shown wherever a Pro view is shown. Pro views are written by Legesher's model
# (enhanced mode of the Legesher Bridge API) and saved under
# docs/snippets/onboarding/pro/ by generate_onboarding_pro.py.
PRO_NOTE = "Written by Legesher's model. Not reviewed by a native speaker."

# The playground runs the examples in the browser on the Python that the
# vendored runtime ships (wheels-manifest.json `pythonTag`), and its engine
# reads that version's pack file when it translates the code back to English.
# A pack can respell a word between versions (Sinhala `print` gains a
# zero-width joiner from 3.13), so the onboarding examples are spelled from
# the runtime's version, not PACK_VERSION_DEFAULT, or Run fails on them.
RUNTIME_MANIFEST = (
    Path(__file__).resolve().parents[1] / "public" / "wheels" / "wheels-manifest.json"
)


def runtime_python_version() -> str:
    return json.loads(RUNTIME_MANIFEST.read_text(encoding="utf-8"))["pythonTag"]


def source_digest(source: str) -> str:
    """The digest a Pro view records of the English source it was made from."""
    import hashlib

    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def _pro_error(path: Path, message: str) -> None:
    print(
        f"error: {path.parent.name}/{path.name}: {message}. Regenerate it with "
        "docs/scripts/generate_onboarding_pro.py, or delete the file.",
        file=sys.stderr,
    )
    raise SystemExit(1)


def load_pro_views(
    pro_dir: Path, sources: dict[str, str], languages: set[str]
) -> dict[str, dict[str, dict]]:
    """Read pro/<lang>.json → {slug: {lang: {code, identifier_glossary, reviewed}}}.

    Each file is model output and must say so (`mode_used: enhanced`,
    `reviewed: false`), made for the Python version the playground runs. A view whose recorded source digest no longer matches
    the English source is stale: it would show a different program from the
    Community view, so it fails the build instead of shipping.
    """
    views: dict[str, dict[str, dict]] = {slug: {} for slug in sources}
    if not pro_dir.is_dir():
        return views
    for path in sorted(pro_dir.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        lang = data.get("language")
        if lang != path.stem or lang not in languages or lang == "en":
            _pro_error(
                path,
                f"language {lang!r} does not match a shipped pack named by the file",
            )
        if data.get("mode_used") != "enhanced":
            _pro_error(path, "mode_used is not 'enhanced', so this is not model output")
        if data.get("python_version") != runtime_python_version():
            _pro_error(
                path,
                f"python_version {data.get('python_version')!r} is not "
                f"{runtime_python_version()!r}, the version the playground runs",
            )
        if data.get("reviewed") is not False:
            _pro_error(
                path, "reviewed must be false: Pro views are unreviewed model output"
            )
        for slug, entry in (data.get("files") or {}).items():
            if slug not in sources:
                _pro_error(path, f"{slug} is not one of the onboarding examples")
            if entry.get("source_sha256") != source_digest(sources[slug]):
                _pro_error(path, f"{slug} was made from an older version of {slug}.py")
            views[slug][lang] = {
                "code": _nfc(entry["code"]),
                "identifier_glossary": {
                    _nfc(k): _nfc(v)
                    for k, v in (entry.get("identifier_glossary") or {}).items()
                },
                "reviewed": False,
            }
    return views


def emit_onboarding(
    snippets_dir: Path,
    out_dir: Path,
    bundles: dict[str, dict],
    ordered: list[str],
    version: str = PACK_VERSION_DEFAULT,
) -> None:
    """Write onboarding/<slug>.json: Community variants plus any Pro views.

    Community is standard mode: the pack's keywords, built-ins and exception
    names, with names, comments and docstrings as written. So no identifier
    glossary is applied here.
    """
    src_dir = snippets_dir / ONBOARDING_DIR
    if not src_dir.is_dir():
        return
    sources: dict[str, str] = {}
    for src_file in sorted(src_dir.glob("*.py")):
        source = src_file.read_text(encoding="utf-8")
        try:
            ast.parse(source)
        except SyntaxError as exc:
            print(
                f"error: {ONBOARDING_DIR}/{src_file.name} is not valid English Python: {exc}",
                file=sys.stderr,
            )
            raise SystemExit(1)
        sources[src_file.stem] = source
    pro = load_pro_views(src_dir / "pro", sources, set(bundles))
    (out_dir / ONBOARDING_DIR).mkdir(parents=True, exist_ok=True)
    runtime_version = runtime_python_version()
    if runtime_version != version:
        shown_terms = _highlight_terms(bundles)
        bundles = load_packs(runtime_version)
        # The editor colours the runtime's words too: where a language's
        # terms differ at that version, the onboarding playground gets its
        # own copy; elsewhere it shares the site's highlight-terms/.
        hl_dir = out_dir / ONBOARDING_DIR / "highlight-terms"
        for code, payload in _highlight_terms(bundles).items():
            if payload != shown_terms.get(code):
                hl_dir.mkdir(parents=True, exist_ok=True)
                (hl_dir / f"{code}.json").write_text(
                    json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8"
                )
    for slug, source in sources.items():
        variants = {
            code: {
                "code": "".join(t for t, _ in categorize_tokens(source, bundles[code]))
            }
            for code in ordered
        }
        payload = {
            "slug": slug,
            "file": f"{slug}.py",
            "variants": variants,
            "pro": dict(sorted(pro[slug].items())),
            "pro_note": PRO_NOTE,
        }
        (out_dir / ONBOARDING_DIR / f"{slug}.json").write_text(
            json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snippets", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--version", default=PACK_VERSION_DEFAULT)
    parser.add_argument(
        "--stories",
        type=Path,
        default=None,
        help="feature stories directory (default: the 'stories' directory beside --snippets, when it exists)",
    )
    parser.add_argument(
        "--tutorials",
        type=Path,
        default=None,
        help="tutorials directory (default: the 'tutorials' directory beside --snippets, when it exists)",
    )
    args = parser.parse_args()
    stories = args.stories
    if stories is None and (args.snippets.parent / "stories").is_dir():
        stories = args.snippets.parent / "stories"
    tutorials = args.tutorials
    if tutorials is None and (args.snippets.parent / "tutorials").is_dir():
        tutorials = args.snippets.parent / "tutorials"
    emit_artifacts(args.snippets, args.out, args.version, stories, tutorials)


if __name__ == "__main__":
    main()
