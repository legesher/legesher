"""`legesher translate --full` reports what the model did, failures included.

When every model call failed (the installed wheel had no style guides), the
command printed `✓ Translated`, exited 0, wrote the keyword-only file and
saved every name as its own translation in the identifier map. These tests
run the real command, translator and backend adapter over a stand-in
provider, and check that:

- a run where the model translated none of what it was sent, and the
  identifier map translated none of the file's names, exits 1, prints no
  success line, says why, and writes neither the output nor the identifier map;
- a run where it translated only some items writes the file and says how
  many were kept as written, in the summary line;
- no failed item is ever stored in the identifier map.

The translations are vocalised Arabic, checked byte for byte.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from legesher.cli.main import cli
from legesher_i18n.api.backends import ProviderBackendAdapter
from legesher_i18n.api.cache import CacheBackend
from legesher_i18n.api.coordinator import TranslationCoordinator
from legesher_i18n.api.providers.base import (
    TranslationError,
    TranslationProvider,
    TranslationResult,
)

SOURCE = """def average(scores):
    # Add up the scores
    total = sum(scores)
    return total / len(scores)
"""

NAMES = {
    "average": unicodedata.normalize("NFC", "مُتَوَسِّط"),
    "scores": unicodedata.normalize("NFC", "دَرَجَات"),
    "total": unicodedata.normalize("NFC", "مَجْمُوع"),
}
COMMENT = "Add up the scores"
ANSWERS = {**NAMES, COMMENT: unicodedata.normalize("NFC", "اِجْمَعِ الدَّرَجَات")}

#: A second file, whose names the ``median`` mode refuses.
MEDIAN = "def median(values):\n    return sorted(values)[len(values) // 2]\n"
MEDIAN_NAMES = {"median", "values"}

MISSING_GUIDE = (
    "Base style guide not found: /venv/site-packages/style-guides/python.yml. "
    "The python.yml file is required."
)


class _Memory(CacheBackend):
    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    def get(self, text, source_lang, target_lang, context_hash=None):
        return self.store.get(
            self._make_key(text, source_lang, target_lang, context_hash)
        )

    def set(
        self, text, source_lang, target_lang, translation, provider, context_hash=None
    ):
        self.store[self._make_key(text, source_lang, target_lang, context_hash)] = (
            translation
        )

    def clear(self):
        self.store.clear()
        return 0

    def get_stats(self):
        return {}


class _Provider(TranslationProvider):
    """Answers from ``ANSWERS``, or fails the way ``mode`` names.

    ``missing-guide`` raises what the installed wheel raised; ``refused`` fails
    every call the way a server answering 500 does; ``texts`` refuses every
    comment, docstring and string batch and answers the names; ``total``
    answers everything except the name ``total``, which comes back empty;
    ``median`` refuses any batch holding a name of ``MEDIAN``.
    """

    name = "stand_in"
    requires_api_key = False

    def __init__(self, mode: str = "ok") -> None:
        self.mode = mode

    def is_available(self) -> bool:
        return True

    def supports(self, source_lang, target_lang) -> bool:
        return True

    async def translate(self, text, source_lang, target_lang, context=None):
        raise AssertionError("--full batches every call")

    async def translate_batch_with_context(self, items, source_lang, target_lang):
        if self.mode == "missing-guide":
            raise FileNotFoundError(MISSING_GUIDE)
        if self.mode == "refused":
            raise TranslationError("API error 500: stub failure")
        if self.mode == "texts" and any(i["context"].get("kind") for i in items):
            raise TranslationError("API error 500: stub failure")
        if self.mode == "median" and any(i["text"] in MEDIAN_NAMES for i in items):
            raise TranslationError("API error 500: stub failure")
        skip = "total" if self.mode == "total" else None
        return [
            TranslationResult(
                text="" if item["text"] == skip else ANSWERS.get(item["text"], ""),
                source_lang=source_lang,
                target_lang=target_lang,
                provider=self.name,
            )
            for item in items
        ]

    async def get_usage(self):
        return None


def _backend(mode: str) -> ProviderBackendAdapter:
    coordinator = TranslationCoordinator(
        providers=[_Provider(mode)], cache=_Memory(), usage_tracker=None
    )
    return ProviderBackendAdapter(coordinator, preferred_provider="stand_in")


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "average.py").write_text(SOURCE, encoding="utf-8")
    return tmp_path


def _run(mode: str, *args: str, **kwargs):
    with patch(
        "legesher.cli.translate._create_llm_backend", return_value=_backend(mode)
    ):
        return CliRunner().invoke(
            cli,
            [
                "translate",
                *args,
                "--to",
                "ar",
                "--full",
                "--llm-backend",
                "openai-compat",
            ],
            **kwargs,
        )


IDENTIFIER_MAP = Path(".legesher") / "identifier_map.json"


def _code(text: str) -> str:
    """The lines that are not comments: a kept comment may name a name."""
    return "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith("#")
    )


def _stored(project: Path) -> dict[str, str]:
    data = json.loads((project / IDENTIFIER_MAP).read_text(encoding="utf-8"))
    return {name: langs["ar"] for name, langs in data["identifiers"].items()}


# -- the model translated nothing ---------------------------------------------


@pytest.mark.parametrize(
    ("mode", "reason"),
    [("missing-guide", MISSING_GUIDE), ("refused", "API error 500: stub failure")],
)
def test_nothing_translated_fails_and_writes_nothing(
    project: Path, mode: str, reason: str
) -> None:
    result = _run(mode, "average.py", "--output", "average_ar.py")

    assert result.exit_code == 1, result.output
    assert "✓" not in result.output
    assert (
        "none of the 4 names and texts it sent to the model from average.py"
        in result.stderr
    )
    assert reason in result.stderr
    assert not (project / "average_ar.py").exists()
    assert not (project / IDENTIFIER_MAP).exists()


def test_nothing_translated_from_stdin_prints_no_code(project: Path) -> None:
    result = _run("missing-guide", input=SOURCE)
    assert result.exit_code == 1, result.output
    assert result.stdout == ""
    assert (
        "none of the 4 names and texts it sent to the model from <stdin>"
        in result.stderr
    )


def test_nothing_translated_to_stdout_prints_no_code(project: Path) -> None:
    result = _run("missing-guide", "average.py")
    assert result.exit_code == 1, result.output
    assert result.stdout == ""


def test_a_failed_file_in_a_directory_is_counted_as_failed(project: Path) -> None:
    source = project / "src"
    source.mkdir()
    (source / "average.py").write_text(SOURCE, encoding="utf-8")
    result = _run("missing-guide", str(source), "--output", "out")

    assert result.exit_code == 1, result.output
    assert "✓" not in result.output
    assert "✗ Translated 0/1 files" in result.output
    assert not (project / "out" / "average.py").exists()


# -- the model translated some items --------------------------------------------


def test_some_items_kept_are_counted_in_the_summary_line(project: Path) -> None:
    result = _run("texts", "average.py", "--output", "average_ar.py")

    assert result.exit_code == 0, result.output
    summary = next(
        line for line in result.stdout.splitlines() if line.startswith("✓ Translated")
    )
    assert "1 of 4 names and texts were not translated" in summary
    assert "API error 500" in result.stderr

    out = (project / "average_ar.py").read_text(encoding="utf-8")
    for english, arabic in NAMES.items():
        assert arabic in out and english not in _code(out)
    assert f"# {COMMENT}" in out
    assert _stored(project) == NAMES


def test_a_name_left_untranslated_is_not_saved_as_itself(project: Path) -> None:
    """The saved map holds no ``"total" -> "total"`` entry, so a later run asks again."""
    result = _run("total", "average.py", "--output", "average_ar.py")

    assert result.exit_code == 0, result.output
    assert "1 of 4 names and texts were not translated" in result.stdout
    stored = _stored(project)
    assert "total" not in stored, stored
    assert stored == {k: v for k, v in NAMES.items() if k != "total"}
    assert "total" in _code((project / "average_ar.py").read_text(encoding="utf-8"))


def test_some_items_kept_are_counted_for_a_directory(project: Path) -> None:
    source = project / "src"
    source.mkdir()
    (source / "average.py").write_text(SOURCE, encoding="utf-8")
    result = _run("texts", str(source), "--output", "out")

    assert result.exit_code == 0, result.output
    # The count is in the summary line itself, not only in a progress line.
    assert "✓ Translated 1/1 files (1 of 4 names and texts" in result.stdout


# -- the model translated everything --------------------------------------------


def test_everything_translated(project: Path) -> None:
    result = _run("ok", "average.py", "--output", "average_ar.py")

    assert result.exit_code == 0, result.output
    assert "✓ Translated average.py → average_ar.py\n" in result.stdout
    out = (project / "average_ar.py").read_text(encoding="utf-8")
    for english, arabic in NAMES.items():
        assert arabic in out and english not in out
    assert ANSWERS[COMMENT] in out
    assert unicodedata.is_normalized("NFC", out)
    assert _stored(project) == NAMES


def test_a_failed_run_leaves_an_existing_map_as_it_was(project: Path) -> None:
    """The map from a good run survives a failed one unchanged."""
    assert _run("ok", "average.py", "--output", "first.py").exit_code == 0
    before = (project / IDENTIFIER_MAP).read_bytes()
    (project / "more.py").write_text(
        "def median(values):\n    pass\n", encoding="utf-8"
    )

    result = _run("missing-guide", "more.py", "--output", "more_ar.py")

    assert result.exit_code == 1, result.output
    assert (project / IDENTIFIER_MAP).read_bytes() == before
    assert "median" not in _stored(project)


# -- a directory run with a failed file still saves the map ---------------------


def test_a_failed_file_in_a_directory_keeps_the_names_of_the_others(
    project: Path,
) -> None:
    source = project / "src"
    source.mkdir()
    (source / "average.py").write_text(SOURCE, encoding="utf-8")
    (source / "median.py").write_text(MEDIAN, encoding="utf-8")

    result = _run("median", str(source), "--output", "out")

    assert result.exit_code == 1, result.output
    assert "✗ Translated 1/2 files" in result.stdout
    assert (project / "out" / "average.py").exists()
    assert not (project / "out" / "median.py").exists()
    # The names chosen for the file that was written are kept for the next run.
    assert _stored(project) == NAMES


# -- names from the map count as translated -------------------------------------


def test_a_second_run_with_the_names_in_the_map_is_still_a_partial_result(
    project: Path,
) -> None:
    """Run 2 sends only the comment; it fails, but the names came from the map."""
    assert _run("ok", "average.py", "--output", "first.py").exit_code == 0

    result = _run("texts", "average.py", "--output", "second.py")

    assert result.exit_code == 0, result.output
    assert "1 of 4 names and texts were not translated" in result.stdout
    out = (project / "second.py").read_text(encoding="utf-8")
    for arabic in NAMES.values():
        assert arabic in out
    assert f"# {COMMENT}" in out


# -- older siblings: refuse instead of reporting success ------------------------


class _OldAdapter:
    """The adapter as legesher-i18n 0.31.1 and earlier shipped it: no reasons."""

    def translate_text(self, text, source_lang, target_lang, context=None):
        return text

    def translate_batch(self, items, source_lang, target_lang):
        return [item["text"] for item in items]


def test_an_older_legesher_i18n_is_refused(project: Path) -> None:
    with patch(
        "legesher.cli.translate._create_llm_backend", return_value=_OldAdapter()
    ):
        result = CliRunner().invoke(
            cli,
            ["translate", "average.py", "--to", "ar", "--full", "--output", "out.py"],
        )
    assert result.exit_code == 1, result.output
    assert "--full needs newer legesher-core and legesher-i18n" in result.stderr
    assert "pip install --upgrade legesher-core legesher-i18n" in result.stderr
    assert not (project / "out.py").exists()


def test_an_older_legesher_core_is_refused(project: Path) -> None:
    import legesher_core

    real = legesher_core.create_translator

    def without_coverage(*args, **kwargs):
        translator = real(*args, **kwargs)
        del translator.last_coverage  # as legesher-core 0.31.1 and earlier
        return translator

    with patch.object(legesher_core, "create_translator", without_coverage):
        result = _run("ok", "average.py", "--output", "out.py")
    assert result.exit_code == 1, result.output
    assert "--full needs newer legesher-core and legesher-i18n" in result.stderr
    assert not (project / "out.py").exists()


# -- the default backend, Anthropic, through the real CLI path ------------------


def test_the_anthropic_path_stores_no_name_the_model_left_out(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The model's JSON answer leaves out ``total``: it is counted, not stored, not cached."""
    import sqlite3
    from contextlib import closing

    from legesher_i18n.api.providers.anthropic import AnthropicProvider

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")

    async def model(system_prompt, user_prompt, **kwargs):
        if COMMENT in user_prompt:
            return json.dumps([ANSWERS[COMMENT]], ensure_ascii=False), 1, 1
        names = {k: v for k, v in NAMES.items() if k != "total"}
        return json.dumps(names, ensure_ascii=False), 1, 1

    with (
        patch("legesher_i18n.api.providers.anthropic.AsyncAnthropic"),
        patch.object(AnthropicProvider, "complete", side_effect=model),
    ):
        result = CliRunner().invoke(
            cli,
            ["translate", "average.py", "--to", "ar", "--full", "--output", "out.py"],
        )

    assert result.exit_code == 0, result.output
    assert "1 of 4 names and texts were not translated" in result.stdout
    assert "the model's answer has no translation for 'total'" in result.stderr
    assert "total" not in _stored(project)
    with closing(sqlite3.connect(project / ".legesher" / "cache.db")) as db:
        cached = {text for (text,) in db.execute("select text from cache")}
    # Neither the name itself nor an empty answer is cached for it.
    assert "total" not in cached, cached


# -- a map an earlier release poisoned, and a directory where every file fails --


def test_names_mapped_to_themselves_do_not_hide_a_failed_run(project: Path) -> None:
    """Earlier releases saved ``"total": {"ar": "total"}`` after a failed run.

    Reusing those entries changes nothing in the output, so a run where every
    model call fails is still a failure.
    """
    poisoned = {
        "version": 1,
        "source_lang": "en",
        "identifier_count": len(NAMES),
        "identifiers": {name: {"ar": name} for name in NAMES},
    }
    (project / ".legesher").mkdir()
    (project / IDENTIFIER_MAP).write_text(json.dumps(poisoned), encoding="utf-8")
    before = (project / IDENTIFIER_MAP).read_bytes()

    result = _run("refused", "average.py", "--output", "out.py")

    assert result.exit_code == 1, result.output
    assert "✓" not in result.output
    assert "none of the 1 name or text it sent to the model" in result.stderr
    assert not (project / "out.py").exists()
    assert (project / IDENTIFIER_MAP).read_bytes() == before


def test_a_directory_where_every_file_fails_writes_no_map(project: Path) -> None:
    source = project / "src"
    source.mkdir()
    (source / "average.py").write_text(SOURCE, encoding="utf-8")

    result = _run("missing-guide", str(source), "--output", "out")

    assert result.exit_code == 1, result.output
    assert "✗ Translated 0/1 files" in result.stdout
    assert not (project / IDENTIFIER_MAP).exists()


# -- the count is in the summary line in every mode -----------------------------

KEPT = "(1 of 4 names and texts were not translated and are kept as written)"


@pytest.mark.parametrize(
    ("args", "from_stdin", "stream", "line"),
    [
        (
            ["average.py", "--output", "out.py"],
            False,
            "stdout",
            f"✓ Translated average.py → out.py {KEPT}",
        ),
        (["--output", "out.py"], True, "stdout", f"✓ Translated to out.py {KEPT}"),
        (["average.py"], False, "stderr", f"Translated average.py {KEPT}"),
        ([], True, "stderr", f"Translated {KEPT}"),
    ],
    ids=["file-to-file", "stdin-to-file", "file-to-stdout", "stdin-to-stdout"],
)
def test_the_kept_count_is_in_the_summary_line_in_every_mode(
    project: Path, args: list[str], from_stdin: bool, stream: str, line: str
) -> None:
    result = _run("texts", *args, input=SOURCE if from_stdin else None)
    assert result.exit_code == 0, result.output
    assert line in getattr(result, stream).splitlines(), getattr(result, stream)


def test_nothing_translated_from_stdin_to_a_file_writes_nothing(project: Path) -> None:
    result = _run("missing-guide", "--output", "out.py", input=SOURCE)
    assert result.exit_code == 1, result.output
    assert "✓" not in result.output
    assert not (project / "out.py").exists()
    assert not (project / IDENTIFIER_MAP).exists()


def test_the_directory_summary_adds_up_every_written_file(project: Path) -> None:
    source = project / "src"
    source.mkdir()
    (source / "a.py").write_text(SOURCE, encoding="utf-8")
    (source / "b.py").write_text(SOURCE, encoding="utf-8")

    result = _run("texts", str(source), "--output", "out")

    assert result.exit_code == 0, result.output
    # Each file keeps its comment; the second file reuses the names from the map.
    assert "✓ Translated 2/2 files (2 of 8 names and texts" in result.stdout
