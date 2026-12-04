"""The onboarding page's three examples: generated variants and Pro views.

The onboarding playground shows its own copies of three samples, each with a
comment (and a docstring where there is a function), so that the Community
view (the language pack's words only) and the Pro view (Legesher's model also
localizes names, comments and docstrings) differ. Community variants are
generated from the English sources like every other snippet, but with no
identifier glossary: names stay as written. Pro views are model output, saved
by generate_onboarding_pro.py; the generator carries them through only when
they still match the English source they were made from.
"""

import hashlib
import json
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
DOCS = SCRIPTS.parent
SNIPPETS = DOCS / "snippets"
ONBOARDING = SNIPPETS / "onboarding"
EXPECTED_FILES = ["hello-world.py", "loops.py", "functions.py"]

sys.path.insert(0, str(SCRIPTS))
import generate_snippets  # noqa: E402

# Sinhala with a zero-width joiner, as test data only: a word built from a
# conjunct the engine must carry byte for byte (U+0DC1 U+0DCA U+200D U+0DBB U+0DD3).
SINHALA_ZWJ = "ශ්‍රී"


def _run_generator(snippets: Path, out: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPTS / "generate_snippets.py"),
            "--snippets",
            str(snippets),
            "--out",
            str(out),
        ],
        capture_output=True,
        text=True,
    )


@pytest.fixture(scope="module")
def emitted(tmp_path_factory):
    out = tmp_path_factory.mktemp("out")
    proc = _run_generator(SNIPPETS, out)
    assert proc.returncode == 0, proc.stderr
    return out


def _copy_snippets(tmp_path: Path) -> Path:
    """A private copy of docs/snippets/ (onboarding sources only) to vary."""
    src = tmp_path / "snippets"
    (src / "onboarding").mkdir(parents=True)
    for name in EXPECTED_FILES:
        (src / "onboarding" / name).write_text(
            (ONBOARDING / name).read_text(encoding="utf-8"), encoding="utf-8"
        )
    return src


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _pro_file(src: Path, lang: str, files: dict, **overrides) -> Path:
    body = {
        "language": lang,
        "mode_used": "enhanced",
        "reviewed": False,
        "python_version": RUNTIME_VERSION,
        "files": files,
    }
    body.update(overrides)
    path = src / "onboarding" / "pro" / f"{lang}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    return path


def _pro_entry(slug: str, code: str, glossary: dict | None = None) -> dict:
    english = (ONBOARDING / f"{slug}.py").read_text(encoding="utf-8")
    return {
        "source_sha256": _sha(english),
        "code": code,
        "identifier_glossary": glossary or {},
    }


# The Python version the playground's in-browser runtime runs, and so the
# pack version its engine reads when it translates the code back to English.
RUNTIME_VERSION = json.loads(
    (DOCS / "public" / "wheels" / "wheels-manifest.json").read_text(encoding="utf-8")
)["pythonTag"]


def test_onboarding_variants_use_the_pack_version_the_playground_runs(emitted):
    """The examples are run, not only shown: their words must be the runtime's.

    A pack can respell a word between Python versions (Sinhala `print` gains a
    zero-width joiner from 3.13). A variant spelled from an older version file
    reads as an unknown name to the runtime's engine, and Run fails with a
    NameError.
    """
    assert generate_snippets.runtime_python_version() == RUNTIME_VERSION
    shown = generate_snippets.load_packs(generate_snippets.PACK_VERSION_DEFAULT)
    runtime = generate_snippets.load_packs(RUNTIME_VERSION)
    for name in EXPECTED_FILES:
        slug = name.removesuffix(".py")
        english = (ONBOARDING / name).read_text(encoding="utf-8")
        data = json.loads(
            (emitted / "onboarding" / f"{slug}.json").read_text(encoding="utf-8")
        )
        for lang, variant in data["variants"].items():
            at_runtime = "".join(
                t
                for t, _ in generate_snippets.categorize_tokens(english, runtime[lang])
            )
            older = "".join(
                t for t, _ in generate_snippets.categorize_tokens(english, shown[lang])
            )
            assert variant["code"] == at_runtime, (
                f"{slug}/{lang}: spelled from {generate_snippets.PACK_VERSION_DEFAULT}"
                if variant["code"] == older
                else f"{slug}/{lang}"
            )


def test_the_three_onboarding_sources_exist_and_are_english_python():
    assert sorted(p.name for p in ONBOARDING.glob("*.py")) == sorted(EXPECTED_FILES)
    for name in EXPECTED_FILES:
        source = (ONBOARDING / name).read_text(encoding="utf-8")
        compile(source, name, "exec")


def test_each_source_has_a_comment_and_each_function_a_docstring():
    import ast

    for name in EXPECTED_FILES:
        source = (ONBOARDING / name).read_text(encoding="utf-8")
        assert any(line.lstrip().startswith("#") for line in source.splitlines()), name
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.FunctionDef):
                assert ast.get_docstring(node), f"{name}: {node.name} has no docstring"


def test_the_onboarding_sources_run_the_same_program_as_the_docs_samples():
    """Only a comment and docstrings are added: the output must not change."""
    import contextlib
    import io

    def run(source: str) -> str:
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            exec(compile(source, "<sample>", "exec"), {})
        return buffer.getvalue()

    for name in EXPECTED_FILES:
        docs_sample = (SNIPPETS / name).read_text(encoding="utf-8")
        onboarding = (ONBOARDING / name).read_text(encoding="utf-8")
        assert run(onboarding) == run(docs_sample), name


def test_onboarding_variants_are_emitted_for_every_language(emitted):
    langs = [
        entry["code"]
        for entry in json.loads((emitted / "snippet-langs.json").read_text())
    ]
    for name in EXPECTED_FILES:
        slug = name.removesuffix(".py")
        data = json.loads(
            (emitted / "onboarding" / f"{slug}.json").read_text(encoding="utf-8")
        )
        assert data["slug"] == slug
        assert data["file"] == name
        assert sorted(data["variants"]) == sorted(langs)
        english = (ONBOARDING / name).read_text(encoding="utf-8")
        assert data["variants"]["en"]["code"] == english


def test_community_variants_keep_names_comments_and_docstrings_as_written(emitted):
    """Standard mode: pack words only. The pilot glossaries are not applied."""
    glossaries = generate_snippets.load_identifier_glossaries(SNIPPETS)
    bundles = generate_snippets.load_packs(RUNTIME_VERSION)
    for name in EXPECTED_FILES:
        slug = name.removesuffix(".py")
        english = (ONBOARDING / name).read_text(encoding="utf-8")
        data = json.loads(
            (emitted / "onboarding" / f"{slug}.json").read_text(encoding="utf-8")
        )
        for lang, variant in data["variants"].items():
            expected = "".join(
                t
                for t, _ in generate_snippets.categorize_tokens(english, bundles[lang])
            )
            assert variant["code"] == expected, f"{slug}/{lang}"
            for line in english.splitlines():
                stripped = line.strip()
                if stripped.startswith("#") or stripped.startswith('"""'):
                    assert stripped in variant["code"], (
                        f"{slug}/{lang}: {stripped!r} changed"
                    )
            for localized in glossaries.get(lang, {}).get(slug, {}).values():
                if localized not in english:
                    assert localized not in variant["code"], (
                        f"{slug}/{lang}: glossary word {localized!r} applied"
                    )


def test_docs_snippets_and_the_playground_samples_are_unchanged_by_the_onboarding_copies(
    emitted,
):
    committed = DOCS / "generated" / "snippets"
    for path in sorted(committed.glob("*.json")):
        assert (emitted / "snippets" / path.name).read_text(
            encoding="utf-8"
        ) == path.read_text(encoding="utf-8"), path.name
    assert sorted(p.name for p in (emitted / "snippets").glob("*.json")) == sorted(
        p.name for p in committed.glob("*.json")
    )


def test_no_pro_view_is_emitted_without_a_model_output_file(tmp_path):
    src = _copy_snippets(tmp_path)
    proc = _run_generator(src, tmp_path / "out")
    assert proc.returncode == 0, proc.stderr
    for name in EXPECTED_FILES:
        data = json.loads(
            (tmp_path / "out" / "onboarding" / name.replace(".py", ".json")).read_text()
        )
        assert data["pro"] == {}


def test_a_current_pro_view_is_carried_through_byte_for_byte(tmp_path):
    src = _copy_snippets(tmp_path)
    code = f"{SINHALA_ZWJ} = 1\n"
    _pro_file(
        src,
        "si",
        {"hello-world": _pro_entry("hello-world", code, {"greet": SINHALA_ZWJ})},
    )
    proc = _run_generator(src, tmp_path / "out")
    assert proc.returncode == 0, proc.stderr
    data = json.loads(
        (tmp_path / "out" / "onboarding" / "hello-world.json").read_text(
            encoding="utf-8"
        )
    )
    pro = data["pro"]["si"]
    assert pro["code"].encode("utf-8") == code.encode("utf-8")
    assert unicodedata.is_normalized("NFC", pro["code"])
    assert pro["identifier_glossary"] == {"greet": SINHALA_ZWJ}
    assert pro["reviewed"] is False
    assert data["pro_note"]
    other = json.loads(
        (tmp_path / "out" / "onboarding" / "loops.json").read_text(encoding="utf-8")
    )
    assert other["pro"] == {}


def test_a_pro_view_made_from_an_older_source_fails_the_build(tmp_path):
    src = _copy_snippets(tmp_path)
    entry = _pro_entry("loops", "x = 1\n")
    entry["source_sha256"] = _sha("print('an older source')\n")
    path = _pro_file(src, "si", {"loops": entry})
    proc = _run_generator(src, tmp_path / "out")
    assert proc.returncode != 0
    assert f"{path.parent.name}/{path.name}" in proc.stderr
    assert "loops" in proc.stderr


@pytest.mark.parametrize(
    "overrides, needle",
    [
        ({"reviewed": True}, "reviewed"),
        ({"mode_used": "standard"}, "mode_used"),
        ({"language": "xx"}, "language"),
        ({"python_version": "3.12"}, "python_version"),
        ({"python_version": None}, "python_version"),
    ],
)
def test_a_pro_file_without_the_model_output_markers_fails_the_build(
    tmp_path, overrides, needle
):
    src = _copy_snippets(tmp_path)
    path = _pro_file(src, "si", {"loops": _pro_entry("loops", "x = 1\n")}, **overrides)
    proc = _run_generator(src, tmp_path / "out")
    assert proc.returncode != 0
    assert path.name in proc.stderr
    assert needle in proc.stderr


def test_a_pro_view_for_an_unknown_example_fails_the_build(tmp_path):
    src = _copy_snippets(tmp_path)
    entry = _pro_entry("loops", "x = 1\n")
    path = _pro_file(src, "si", {"classes": entry})
    proc = _run_generator(src, tmp_path / "out")
    assert proc.returncode != 0
    assert path.name in proc.stderr
    assert "classes" in proc.stderr


def test_the_onboarding_highlight_terms_follow_the_runtime_version(emitted):
    """Where a language's words differ at the runtime's version, the onboarding
    playground gets that version's highlight terms; elsewhere it shares the
    site's. Every language is checked, from the packs themselves."""
    shown = generate_snippets._highlight_terms(
        generate_snippets.load_packs(generate_snippets.PACK_VERSION_DEFAULT)
    )
    runtime = generate_snippets._highlight_terms(
        generate_snippets.load_packs(RUNTIME_VERSION)
    )
    terms_dir = emitted / "onboarding" / "highlight-terms"
    written = (
        sorted(p.stem for p in terms_dir.glob("*.json")) if terms_dir.is_dir() else []
    )
    expected = sorted(lang for lang in runtime if runtime[lang] != shown[lang])
    assert written == expected
    for lang in written:
        data = json.loads((terms_dir / f"{lang}.json").read_text(encoding="utf-8"))
        assert data == runtime[lang], lang
