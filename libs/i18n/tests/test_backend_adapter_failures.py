"""A failed item comes back from the backend adapter as ``None``, with a reason.

``ProviderBackendAdapter`` used to answer a failed item with its original
text. The translator could not tell that from a model keeping a name, so a
run where every call failed (the style guides missing from the wheel) wrote
the keyword-only file under a success line and stored each name as its own
translation. Now a failed item is ``None`` and ``take_failures`` says why.
"""

from __future__ import annotations

import json
import unicodedata
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from legesher_i18n.api.backends import ProviderBackendAdapter
from legesher_i18n.api.coordinator import TranslationCoordinator
from legesher_i18n.api.providers.base import TranslationError, TranslationResult
from tests.test_batch_economics import (
    CountingBatchProvider,
    DictCache,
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
    """Answers every item except ``identifier_1``, which comes back ``blank``."""

    def __init__(self, blank: str = ""):
        super().__init__()
        self.blank = blank

    async def translate_batch_with_context(self, items, source_lang, target_lang):
        return [
            TranslationResult(
                text=self.blank
                if item["text"] == "identifier_1"
                else f"t:{item['text']}",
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


@pytest.mark.parametrize("blank", ["", "   "])
def test_only_the_failed_item_is_none(blank: str) -> None:
    adapter = ProviderBackendAdapter(make_coordinator(PartlyEmptyProvider(blank)))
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


# -- the Anthropic batch path: a name the model's answer leaves out -------------

NAMES = {
    "average": unicodedata.normalize("NFC", "مُتَوَسِّط"),
    "scores": unicodedata.normalize("NFC", "دَرَجَات"),
}
ITEMS = [
    {"text": t, "context": {"role": "variable"}} for t in ("average", "scores", "total")
]


def _anthropic_answer(text: str) -> MagicMock:
    response = MagicMock()
    response.content = [MagicMock(type="text", text=text)]
    response.usage = MagicMock(
        input_tokens=100,
        output_tokens=20,
        cache_read_input_tokens=0,
        cache_creation_input_tokens=0,
    )
    return response


@pytest.fixture
def anthropic():
    """The real provider, with its client replaced: no network, no key."""
    with patch("legesher_i18n.api.providers.anthropic.AsyncAnthropic"):
        from legesher_i18n.api.providers.anthropic import AnthropicProvider

        provider = AnthropicProvider(api_key="sk-ant-test-key")
    provider.client.messages.create = AsyncMock(
        return_value=_anthropic_answer(json.dumps(NAMES, ensure_ascii=False))
    )
    return provider


@pytest.mark.asyncio
async def test_a_name_left_out_comes_back_empty_with_a_reason(anthropic) -> None:
    """Before, the provider answered it with ``"total"`` itself, as a translation."""
    results = await anthropic.translate_batch_with_context(ITEMS, "en", "ar")
    assert [r.text for r in results] == [NAMES["average"], NAMES["scores"], ""]
    assert (
        results[2].metadata["error"]
        == "the model's answer has no translation for 'total'"
    )
    assert "error" not in results[0].metadata
    # The batch's token counts still ride on the first result.
    assert results[0].metadata["input_tokens"] == 100


@pytest.mark.asyncio
async def test_the_first_name_left_out_still_carries_the_token_counts(
    anthropic,
) -> None:
    items = list(reversed(ITEMS))  # "total" first
    results = await anthropic.translate_batch_with_context(items, "en", "ar")
    assert results[0].text == ""
    assert results[0].metadata["input_tokens"] == 100


@pytest.mark.asyncio
async def test_an_empty_text_answer_comes_back_empty_with_a_reason(anthropic) -> None:
    anthropic.client.messages.create = AsyncMock(
        return_value=_anthropic_answer('["اِجْمَعِ الدَّرَجَات", ""]')
    )
    items = [
        {"text": "Add up the scores", "context": {"kind": "comment"}},
        {"text": "Return the mean", "context": {"kind": "comment"}},
    ]
    results = await anthropic.translate_batch_with_context(items, "en", "ar")
    assert results[1].text == ""
    assert "no translation for 'Return the mean'" in results[1].metadata["error"]


def test_through_the_adapter_the_left_out_name_is_none_and_not_cached(
    anthropic,
) -> None:
    cache = DictCache()
    adapter = ProviderBackendAdapter(
        TranslationCoordinator(providers=[anthropic], cache=cache, usage_tracker=None),
        preferred_provider="anthropic",
    )
    answers = adapter.translate_batch(ITEMS, "en", "ar")

    assert answers == [NAMES["average"], NAMES["scores"], None]
    assert adapter.take_failures() == [
        "the model's answer has no translation for 'total'"
    ]
    # Only the two answers are cached: the failure is not served again.
    assert sorted(cache.store.values()) == sorted(NAMES.values())
