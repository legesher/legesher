"""What ``AnthropicProvider.complete`` reads from a Messages API response.

The client is the real SDK over a stubbed transport, so each reply is parsed
into the SDK's own block types and the SDK's own request checks run. Nothing
reaches the network.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from anthropic import AsyncAnthropic

from legesher_i18n.api.providers.anthropic import AnthropicProvider
from legesher_i18n.api.providers.base import TranslationError
from legesher_i18n.model_config import (
    ANTHROPIC_MODEL_ENV,
    DEFAULT_ANTHROPIC_MAX_TOKENS,
    DEFAULT_ANTHROPIC_MODEL,
)

try:  # newer SDK releases take their HTTP client from httpx2
    import httpx2 as httpx
except ImportError:
    import httpx

# Combining marks throughout: Devanagari, vocalised Arabic, Sinhala with ZWJ.
HINDI = "क्षेत्रफल_गिनती"
ARABIC = "مُتَوَسِّط"
SINHALA = "ශ්\u200dරී_ගණන"

THINKING = {"type": "thinking", "thinking": "", "signature": "sig"}
REDACTED = {"type": "redacted_thinking", "data": "opaque"}


def text(value: str) -> dict:
    return {"type": "text", "text": value}


class StubApi:
    """Answers every request with one canned message and records the requests."""

    def __init__(self) -> None:
        self.requests: list[dict] = []
        self.reply: dict = {}

    def answers(self, *blocks: dict, stop_reason: str = "end_turn", **extra) -> None:
        self.reply = {
            "id": "msg_stub",
            "type": "message",
            "role": "assistant",
            "model": "claude-stub",
            "content": list(blocks),
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 300, "output_tokens": 90},
            **extra,
        }

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(json.loads(request.content))
        return httpx.Response(200, json=self.reply)


@pytest.fixture
def api() -> StubApi:
    return StubApi()


@pytest.fixture
def provider(api, monkeypatch) -> AnthropicProvider:
    monkeypatch.delenv(ANTHROPIC_MODEL_ENV, raising=False)
    built = AnthropicProvider(api_key="sk-ant-test")
    built.client = AsyncAnthropic(
        api_key="sk-ant-test",
        max_retries=0,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(api.handle)),
    )
    return built


class TestAnswerText:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "first", [THINKING, REDACTED], ids=["thinking", "redacted"]
    )
    @pytest.mark.parametrize("answer", [HINDI, ARABIC, SINHALA], ids=["hi", "ar", "si"])
    async def test_a_thinking_block_first_is_skipped(
        self, provider, api, first, answer
    ):
        api.answers(first, text(answer))

        assert await provider.complete("system", "user") == (answer, 300, 90)

    @pytest.mark.asyncio
    async def test_text_blocks_are_joined_byte_for_byte(self, provider, api):
        # The split falls between a letter and its vowel mark.
        api.answers(text(ARABIC[:1]), THINKING, text(ARABIC[1:]))

        answer, _, _ = await provider.complete("system", "user")

        assert answer == ARABIC

    @pytest.mark.asyncio
    async def test_a_batch_reads_the_names_after_a_thinking_block(self, provider, api):
        names = {"area_count": HINDI, "average": ARABIC}
        api.answers(THINKING, text(json.dumps(names, ensure_ascii=False)))

        results = await provider.translate_batch_with_context(
            [{"text": name, "context": {"role": "variable"}} for name in names],
            "en",
            "hi",
        )

        assert [r.text for r in results] == [HINDI, ARABIC]


class TestUnfinishedAnswer:
    @pytest.mark.asyncio
    async def test_a_refusal_names_the_stop_reason_and_category(self, provider, api):
        api.answers(
            text(HINDI),
            stop_reason="refusal",
            stop_details={"type": "refusal", "category": "cyber", "explanation": None},
        )

        with pytest.raises(
            TranslationError, match=r"declined.*stop_reason=refusal, category=cyber"
        ):
            await provider.complete("system", "user")

    @pytest.mark.asyncio
    async def test_a_refusal_without_details_is_still_named(self, provider, api):
        api.answers(stop_reason="refusal")

        with pytest.raises(TranslationError, match=r"declined.*stop_reason=refusal\)"):
            await provider.complete("system", "user")

    def test_the_category_is_read_from_a_typed_stop_details(self, provider):
        # Newer SDK releases parse the field into an object, not a dict.
        response = SimpleNamespace(
            stop_reason="refusal", stop_details=SimpleNamespace(category="bio")
        )

        with pytest.raises(TranslationError, match="declined.*category=bio"):
            provider._answer_text(response)

    @pytest.mark.asyncio
    async def test_an_answer_cut_off_at_the_limit_is_reported_as_cut_off(
        self, provider, api
    ):
        provider.max_tokens = 90
        # The JSON repair reads a translation out of this unfinished answer, so
        # without the check it would pass as complete.
        api.answers(
            text(f'{{"translation": "{HINDI}", "rationale": "'),
            stop_reason="max_tokens",
        )

        with pytest.raises(
            TranslationError, match=r"cut off at the 90-token.*stop_reason=max_tokens"
        ):
            await provider.translate("area", "en", "hi", context={"role": "variable"})

    @pytest.mark.asyncio
    async def test_a_full_context_window_is_reported_as_cut_off(self, provider, api):
        api.answers(text(ARABIC[:3]), stop_reason="model_context_window_exceeded")

        with pytest.raises(
            TranslationError, match="cut off.*model_context_window_exceeded"
        ):
            await provider.complete("system", "user")

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "blocks",
        [[], [THINKING], [text(" \n")]],
        ids=["empty", "thinking-only", "blank-text"],
    )
    async def test_an_answer_with_no_text_is_an_error(self, provider, api, blocks):
        api.answers(*blocks)

        with pytest.raises(TranslationError, match="no text.*stop_reason=end_turn"):
            await provider.complete("system", "user")

    @pytest.mark.asyncio
    @pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
    async def test_it_is_sent_once_and_its_tokens_are_counted(
        self, provider, api, stop_reason
    ):
        api.answers(THINKING, stop_reason=stop_reason)

        with pytest.raises(TranslationError):
            await provider.complete("system", "user")

        assert len(api.requests) == 1
        assert (provider.total_input_tokens, provider.total_output_tokens) == (300, 90)

    @pytest.mark.asyncio
    async def test_a_refused_batch_carries_the_reason(self, provider, api):
        api.answers(stop_reason="refusal")

        with pytest.raises(TranslationError, match="batch failed.*declined.*refusal"):
            await provider.translate_batch_with_context(
                [{"text": "area", "context": {"role": "variable"}}], "en", "hi"
            )


class TestDefaults:
    @pytest.mark.asyncio
    async def test_the_request_carries_the_packaged_model_and_limit(
        self, provider, api
    ):
        # The SDK refuses a non-streaming request whose limit is too high, so
        # this also shows that the packaged limit is one it accepts.
        api.answers(text(ARABIC))

        await provider.complete("system", "user")

        assert api.requests[0]["model"] == DEFAULT_ANTHROPIC_MODEL
        assert api.requests[0]["max_tokens"] == DEFAULT_ANTHROPIC_MAX_TOKENS
