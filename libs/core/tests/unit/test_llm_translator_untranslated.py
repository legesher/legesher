"""Items a backend could not translate: kept as written, never recorded.

A backend returns ``None`` for an item it could not translate. The translator
keeps that item's original text, writes nothing to the identifier map for it,
and counts it in ``last_coverage``, so a caller can tell a full translation
from one where the model translated little or nothing.

Before this, a failed backend answered with the original text. The translator
could not tell that from a model keeping a name, so a run where every model
call failed stored each name as its own translation (``"total" -> "total"``),
and every later run reused those entries instead of asking again.

The translations are vocalised Arabic, so the names that do reach the output
carry combining marks, and the checks are byte for byte.
"""

from __future__ import annotations

import unicodedata

import pytest

from legesher_core.exceptions import InvalidCodeError
from legesher_core.tree_sitter.identifier_map import IdentifierMap
from legesher_core.tree_sitter.llm_translator import LLMTranslator
from legesher_core.types import TranslationCoverage
from legesher_i18n import LanguagePackLoader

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

#: Three names and one comment are sent on a first run with an empty map.
SENT = len(NAMES) + 1


class Backend:
    """Answers from ``ANSWERS``; ``failed`` (``None`` by default) for every text in ``fail``."""

    def __init__(
        self,
        fail: frozenset[str] = frozenset(),
        short_by: int = 0,
        failed: str | None = None,
    ):
        self.fail = fail
        self.short_by = short_by
        self.failed = failed
        self.sent: list[str] = []

    def translate_text(self, text, source_lang, target_lang, context=None):
        raise AssertionError("the translator batches every call")

    def translate_batch(self, items, source_lang, target_lang):
        self.sent.extend(item["text"] for item in items)
        answers = [
            self.failed if item["text"] in self.fail else ANSWERS[item["text"]]
            for item in items
        ]
        return answers[: len(answers) - self.short_by]


class Raising(Backend):
    def translate_batch(self, items, source_lang, target_lang):
        raise RuntimeError("provider batch failed")


@pytest.fixture(scope="module")
def arabic():
    return LanguagePackLoader().load("ar", target="python", version="3.10")


def make(arabic, backend, identifier_map=None) -> LLMTranslator:
    return LLMTranslator(
        keyword_map=arabic.keywords,
        builtin_map=arabic.builtins,
        backend=backend,
        identifier_map=identifier_map,
    )


def test_every_item_translated(arabic) -> None:
    translator = make(arabic, Backend())
    out = translator.translate_code(SOURCE, "en", "ar")
    assert translator.last_coverage == TranslationCoverage(SENT, 0)
    assert not translator.last_coverage.translated_nothing
    for english, arabic_name in NAMES.items():
        assert arabic_name in out
        assert english not in out
        assert translator.identifier_map.get(english, "ar") == arabic_name
    assert unicodedata.is_normalized("NFC", out)


def test_nothing_translated_keeps_the_text_and_records_nothing(arabic) -> None:
    """The failure this ticket is about: every item comes back ``None``."""
    existing = IdentifierMap()
    existing.add("mean", "ar", NAMES["average"])
    translator = make(arabic, Backend(fail=frozenset(ANSWERS)), existing)

    out = translator.translate_code(SOURCE, "en", "ar")

    assert translator.last_coverage == TranslationCoverage(SENT, SENT)
    assert translator.last_coverage.translated_nothing
    for english in NAMES:
        assert english in out
        assert translator.identifier_map.get(english, "ar") is None, english
    assert COMMENT in out
    # The keywords still come from the pack, and the map keeps what it had.
    assert arabic.keywords["def"] in out
    assert len(translator.identifier_map) == 1


def test_some_items_untranslated(arabic) -> None:
    translator = make(arabic, Backend(fail=frozenset({"total", COMMENT})))
    out = translator.translate_code(SOURCE, "en", "ar")

    assert translator.last_coverage == TranslationCoverage(SENT, 2)
    assert not translator.last_coverage.translated_nothing
    assert NAMES["average"] in out and NAMES["scores"] in out
    assert "total" in out and NAMES["total"] not in out
    assert COMMENT in out
    assert translator.identifier_map.get("total", "ar") is None
    assert translator.identifier_map.get("scores", "ar") == NAMES["scores"]


def test_an_untranslated_name_is_asked_for_again(arabic) -> None:
    """Nothing stored for a failed name, so the next run sends it again."""
    shared = IdentifierMap()
    first = make(arabic, Backend(fail=frozenset({"total"})), shared)
    first.translate_code(SOURCE, "en", "ar")

    backend = Backend()
    second = make(arabic, backend, shared)
    out = second.translate_code(SOURCE, "en", "ar")

    assert "total" in backend.sent
    assert "average" not in backend.sent  # already in the map
    # "total" and the comment were sent; "average" and "scores" came from the map.
    assert second.last_coverage == TranslationCoverage(2, 0, reused=2)
    assert NAMES["total"] in out
    assert shared.get("total", "ar") == NAMES["total"]


def test_a_short_answer_counts_the_missing_items(arabic) -> None:
    translator = make(arabic, Backend(short_by=1))
    translator.translate_code(SOURCE, "en", "ar")
    # The identifier batch lost its last name and the text batch its comment.
    assert translator.last_coverage == TranslationCoverage(SENT, 2)
    assert len(translator.identifier_map) == len(NAMES) - 1


def test_a_backend_that_raises_still_fails_the_call(arabic) -> None:
    """A backend may raise instead of answering ``None``; that still fails."""
    translator = make(arabic, Raising())
    with pytest.raises(InvalidCodeError):
        translator.translate_code(SOURCE, "en", "ar")
    assert len(translator.identifier_map) == 0


def test_coverage_describes_the_last_call_only(arabic) -> None:
    translator = make(arabic, Backend(fail=frozenset(ANSWERS)))
    translator.translate_code(SOURCE, "en", "ar")
    assert translator.last_coverage.translated_nothing
    translator.translate_code("   \n", "en", "ar")
    assert translator.last_coverage == TranslationCoverage(0, 0)


@pytest.mark.parametrize("failed", ["", "   "])
def test_an_empty_answer_counts_as_untranslated(arabic, failed: str) -> None:
    """A backend that answers empty text has not translated the item.

    Before, an empty answer was sanitized into the name ``_empty`` and stored.
    """
    translator = make(arabic, Backend(fail=frozenset({"total"}), failed=failed))
    out = translator.translate_code(SOURCE, "en", "ar")
    assert translator.last_coverage == TranslationCoverage(SENT, 1)
    assert translator.identifier_map.get("total", "ar") is None
    assert "_empty" not in out
    assert "total" in out


def test_names_from_the_map_mean_something_was_translated(arabic) -> None:
    """Only the comment is sent, and it fails: the names still came from the map."""
    shared = IdentifierMap()
    for english, arabic_name in NAMES.items():
        shared.add(english, "ar", arabic_name)
    translator = make(arabic, Backend(fail=frozenset({COMMENT})), shared)

    out = translator.translate_code(SOURCE, "en", "ar")

    assert translator.last_coverage == TranslationCoverage(1, 1, reused=len(NAMES))
    assert translator.last_coverage.items == SENT
    assert not translator.last_coverage.translated_nothing
    assert NAMES["average"] in out


def test_names_mapped_to_themselves_are_not_counted_as_translated(arabic) -> None:
    """An entry an earlier release wrote after a failed run (``total -> total``)."""
    poisoned = IdentifierMap()
    for english in NAMES:
        poisoned.add(english, "ar", english)
    translator = make(arabic, Backend(fail=frozenset(ANSWERS)), poisoned)

    translator.translate_code(SOURCE, "en", "ar")

    assert translator.last_coverage == TranslationCoverage(1, 1, reused=0)
    assert translator.last_coverage.translated_nothing


@pytest.mark.parametrize("entry", ["", "   "])
def test_an_empty_map_entry_is_not_a_translation(arabic, entry: str) -> None:
    """An entry with no text leaves the name as written, so it is not reused.

    The blank entry also checks the replacements: written out, it would turn
    each name into spaces.
    """
    blank = IdentifierMap()
    for english in NAMES:
        blank.add(english, "ar", entry)
    translator = make(arabic, Backend(fail=frozenset(ANSWERS)), blank)

    out = translator.translate_code(SOURCE, "en", "ar")

    assert translator.last_coverage == TranslationCoverage(1, 1, reused=0)
    assert translator.last_coverage.translated_nothing
    for english in NAMES:
        assert english in out
