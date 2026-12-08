"""Tutorials for the docs site: small programs written entirely in one language.

A tutorial is one directory under docs/tutorials/<slug>/:

- tutorial.yml: the language code (`lang`), the program's file name as the
  page shows it (`file`), and the file name of its English version
  (`english_file`);
- program.py: the program as its author wrote it, in that language;
- english.py: the same program in English, as `legesher translate --to en`
  writes it;
- one or more <name>.txt files: what a run prints. output.txt is required.
  Each text file ends with one newline, as the repository's end-of-file hook
  keeps it, so a blank line a run prints last is not kept.

The program is what the page shows and what the reader copies. To show it,
the generator translates english.py into the tutorial's language with the
docs' replica of the engine (generate_snippets.categorize_tokens). The words
that translation changes are the pack's, and the page colours them; the rest
is the author's. A program that differs from that translation is refused,
with the first line that differs, so a pack that respells a word fails the
docs build until the tutorial is updated.
"""

from __future__ import annotations

import ast
import builtins
import io
import json
import keyword
import re
import sys
import tokenize
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import yaml

from generate_snippets import REPO_ROOT, categorize_tokens

sys.path.insert(0, str(REPO_ROOT / "libs" / "core"))
from legesher_core.text_identity import compare_key  # noqa: E402

TUTORIAL_KEYS = frozenset({"lang", "file", "english_file"})
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# The order categorize_tokens tries a NAME in, so a word's kind here is the
# colour the page gives it.
PACK_TABLES = (
    ("keywords", "keyword"),
    ("exceptions_pascal", "exception"),
    ("builtins", "builtin"),
    ("reserved", "reserved"),
)


class TutorialError(Exception):
    """A tutorial that cannot be published as written. The message names the tutorial and file."""


@dataclass(frozen=True)
class Tutorial:
    slug: str
    lang: str
    file_name: str
    english_file_name: str
    program: str
    english: str
    texts: dict[str, str]
    path: Path


def _fail(tutorial_dir: Path, file: str, message: str) -> TutorialError:
    return TutorialError(f"tutorials/{tutorial_dir.name}/{file}: {message}")


def _text(tutorial_dir: Path, file: str) -> str:
    """A UTF-8 file with Unix line endings, a final newline, and NFC text."""
    path = tutorial_dir / file
    if not path.is_file():
        raise _fail(tutorial_dir, file, "missing")
    raw = path.read_bytes()
    if b"\r" in raw:
        raise _fail(tutorial_dir, file, "has Windows line endings; use \\n")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise _fail(tutorial_dir, file, f"is not UTF-8: {exc}") from None
    if not text.endswith("\n"):
        raise _fail(tutorial_dir, file, "must end with a newline")
    if unicodedata.normalize("NFC", text) != text:
        raise _fail(
            tutorial_dir,
            file,
            "is not in Unicode NFC; Legesher stores NFC, so save the file as NFC",
        )
    return text


def _file_name(tutorial_dir: Path, key: str, value: object) -> str:
    if not isinstance(value, str) or not value.endswith(".py") or "/" in value:
        raise _fail(
            tutorial_dir, "tutorial.yml", f"{key} must be a file name ending in .py"
        )
    return unicodedata.normalize("NFC", value)


def load_tutorial(tutorial_dir: Path) -> Tutorial:
    if not SLUG.match(tutorial_dir.name):
        raise _fail(
            tutorial_dir,
            "tutorial.yml",
            "the directory name is the page address: lowercase words joined by hyphens",
        )
    try:
        data = yaml.safe_load(
            (tutorial_dir / "tutorial.yml").read_text(encoding="utf-8")
        )
    except FileNotFoundError:
        raise _fail(tutorial_dir, "tutorial.yml", "missing") from None
    except yaml.YAMLError as exc:
        raise _fail(tutorial_dir, "tutorial.yml", f"not valid YAML: {exc}") from None
    if not isinstance(data, dict) or set(data) != TUTORIAL_KEYS:
        raise _fail(
            tutorial_dir,
            "tutorial.yml",
            f"needs exactly these keys: {', '.join(sorted(TUTORIAL_KEYS))}",
        )
    if not isinstance(data["lang"], str):
        raise _fail(tutorial_dir, "tutorial.yml", "lang must be a language code")
    english = _text(tutorial_dir, "english.py")
    try:
        ast.parse(english)
    except SyntaxError as exc:
        raise _fail(tutorial_dir, "english.py", f"is not valid Python: {exc}") from None
    texts = {
        path.stem: _text(tutorial_dir, path.name)
        for path in sorted(tutorial_dir.glob("*.txt"))
    }
    if "output" not in texts:
        raise _fail(
            tutorial_dir, "output.txt", "missing; it is what the program prints"
        )
    return Tutorial(
        slug=tutorial_dir.name,
        lang=data["lang"],
        file_name=_file_name(tutorial_dir, "file", data["file"]),
        english_file_name=_file_name(
            tutorial_dir, "english_file", data["english_file"]
        ),
        program=_text(tutorial_dir, "program.py"),
        english=english,
        texts=texts,
        path=tutorial_dir,
    )


def load_tutorials(tutorials_dir: Path) -> list[Tutorial]:
    return [
        load_tutorial(path)
        for path in sorted(tutorials_dir.iterdir())
        if path.is_dir() and not path.name.startswith((".", "_"))
    ]


def _names(source: str) -> list[str]:
    return [
        tok.string
        for tok in tokenize.generate_tokens(io.StringIO(source).readline)
        if tok.type == tokenize.NAME
    ]


def _first_difference(expected: str, got: str) -> tuple[int, str, str]:
    want, have = expected.splitlines(), got.splitlines()
    for number, (a, b) in enumerate(zip(want, have), start=1):
        if a != b:
            return number, a, b
    number = min(len(want), len(have)) + 1
    return (
        number,
        want[number - 1] if number <= len(want) else "",
        have[number - 1] if number <= len(have) else "",
    )


def _words_and_names(
    tutorial: Tutorial, bundle: dict
) -> tuple[list[dict[str, str]], list[str]]:
    """The pack's words the program uses (in order of first use), and the author's names."""
    words: dict[str, dict[str, str]] = {}
    names: list[str] = []
    for name in _names(tutorial.english):
        for table, kind in PACK_TABLES:
            if name in bundle[table]:
                words.setdefault(
                    name, {"native": bundle[table][name], "english": name, "kind": kind}
                )
                break
        else:
            if name not in names:
                names.append(name)
    pack_words = {
        compare_key(native): english
        for table, _ in PACK_TABLES
        for english, native in bundle[table].items()
    }
    for name in names:
        if compare_key(name) in pack_words:
            raise _fail(
                tutorial.path,
                "program.py",
                f"the name {name!r} is also the {tutorial.lang} pack's word for "
                f"{pack_words[compare_key(name)]!r}; Legesher would translate it. "
                "Choose another name",
            )
        if (
            keyword.iskeyword(name)
            or keyword.issoftkeyword(name)
            or hasattr(builtins, name)
        ):
            raise _fail(
                tutorial.path,
                "program.py",
                f"the name {name!r} is a Python keyword or built-in in English; "
                "the English version would shadow it. Choose another name",
            )
    return list(words.values()), names


def tutorial_payload(tutorial: Tutorial, bundles: dict[str, dict]) -> dict:
    if tutorial.lang not in bundles or tutorial.lang == "en":
        raise _fail(
            tutorial.path,
            "tutorial.yml",
            f"lang {tutorial.lang!r} is not a language with a pack other than English",
        )
    bundle = bundles[tutorial.lang]
    spans = categorize_tokens(tutorial.english, bundle)
    code = "".join(text for text, _ in spans)
    if code != tutorial.program:
        number, want, have = _first_difference(tutorial.program, code)
        raise _fail(
            tutorial.path,
            "program.py",
            f"line {number} is not what the {tutorial.lang} pack gives for english.py: "
            f"the program has {want!r}, the pack gives {have!r}. A pack word changed, "
            "or the two files disagree",
        )
    english_spans = categorize_tokens(tutorial.english, bundles["en"])
    if "".join(text for text, _ in english_spans) != tutorial.english:
        raise _fail(
            tutorial.path,
            "english.py",
            "the English pack does not give back english.py unchanged; "
            "write it as `legesher translate --to en` does",
        )
    words, names = _words_and_names(tutorial, bundle)
    return {
        "slug": tutorial.slug,
        "lang": tutorial.lang,
        "rtl": bundle["rtl"],
        "file": tutorial.file_name,
        "englishFile": tutorial.english_file_name,
        "program": {"code": code, "spans": [[t, c] for t, c in spans]},
        "english": {
            "code": tutorial.english,
            "spans": [[t, c] for t, c in english_spans],
        },
        "texts": tutorial.texts,
        "words": words,
        "names": names,
    }


def emit_tutorials(
    tutorials_dir: Path, out_dir: Path, bundles: dict[str, dict]
) -> None:
    """Write out_dir/tutorials/<slug>.json for every tutorial; nothing when there are none."""
    tutorials = load_tutorials(tutorials_dir)
    if not tutorials:
        return
    target = out_dir / "tutorials"
    target.mkdir(parents=True, exist_ok=True)
    for tutorial in tutorials:
        (target / f"{tutorial.slug}.json").write_text(
            json.dumps(tutorial_payload(tutorial, bundles), ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
