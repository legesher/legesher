"""A failed item comes back from the backend adapter as ``None``, with a reason.

``ProviderBackendAdapter`` used to answer a failed item with its original
text. The translator could not tell that from a model keeping a name, so a
run where every call failed (the style guides missing from the wheel) wrote
the keyword-only file under a success line and stored each name as its own
translation. Now a failed item is ``None`` and ``take_failures`` says why.
"""

from __future__ import annotations

from legesher_i18n.api.backends import ProviderBackendAdapter
from legesher_i18n.api.providers.base import TranslationError, TranslationResult
from tests.test_batch_economics import (
    CountingBatchProvider,
    identifier_items,
    make_coordinator,
)

MISSING_GUIDE = (
    "Base style guide not found: /venv/site-packages/style-guides/python.yml. "
    "The python.yml file is required."
)


class MissingGuideProvider(CountingBatchProvider):
    """Fails the way the installed wheel did: no style guide to build a prompt."""

    async def translate_batch_with_context(self, items, source_lang, target_lang):
        raise FileNotFoundError(MISSING_GUIDE)


class RefusingProvider(CountingBatchProvider):
    """Fails the way an unreachable or refusing server does."""

    async def translate(self, text, source_lang, target_lang, context=None):
        raise TranslationError("API error 500: stub failure")

    async def translate_batch_with_context(self, items, source_lang, target_lang):
        raise TranslationError("API error 500: stub failure")


class PartlyEmptyProvider(CountingBatchProvider):
    """Answers every item except ``identifier_1``, which comes back empty."""

    async def translate_batch_with_context(self, items, source_lang, target_lang):
        return [
            TranslationResult(
                text="" if item["text"] == "identifier_1" else f"t:{item['text']}",
                source_lang=source_lang,
                target_lang=target_lang,
                provider=self.name,
            )
            for item in items
        ]


def test_an_exception_answers_none_for_every_item() -> None:
    adapter = ProviderBackendAdapter(make_coordinator(MissingGuideProvider()))
    items = identifier_items(3)
    assert adapter.translate_batch(items, "en", "ar") == [None, None, None]
    assert adapter.take_failures() == [MISSING_GUIDE]
    assert adapter.take_failures() == []


def test_a_provider_error_answers_none_and_keeps_one_reason() -> None:
    adapter = ProviderBackendAdapter(make_coordinator(RefusingProvider()))
    assert adapter.translate_batch(identifier_items(2), "en", "ar") == [None, None]
    assert adapter.translate_batch(identifier_items(2), "en", "ar") == [None, None]
    (reason,) = adapter.take_failures()
    assert "API error 500" in reason


def test_only_the_failed_item_is_none() -> None:
    adapter = ProviderBackendAdapter(make_coordinator(PartlyEmptyProvider()))
    answers = adapter.translate_batch(identifier_items(3), "en", "ar")
    assert answers == ["t:identifier_0", None, "t:identifier_2"]
    assert adapter.take_failures() == ["the provider returned no text"]


def test_the_context_free_path_answers_none_too() -> None:
    adapter = ProviderBackendAdapter(make_coordinator(RefusingProvider()))
    items = [{"text": "hello"}, {"text": "world"}]
    assert adapter.translate_batch(items, "en", "ar") == [None, None]
    assert any("API error 500" in reason for reason in adapter.take_failures())


def test_a_working_provider_reports_no_failures() -> None:
    adapter = ProviderBackendAdapter(make_coordinator(CountingBatchProvider()))
    answers = adapter.translate_batch(identifier_items(2), "en", "ar")
    assert answers == ["t:identifier_0", "t:identifier_1"]
    assert adapter.take_failures() == []
