"""The fallback-prompt warning counts the text it translates and never prints it.

When the prompt builder cannot be loaded, the three model providers warn that
a text is being translated with the minimal prompt. The warning says how long
the text is and which languages are involved. These tests run each provider
with a stand-in client and read every field of every log record of the call.

The samples are written in scripts that use combining marks, because a check
on Latin letters proves little: a cut or an escape that is harmless in ASCII
can still leave part of such a word readable.
"""

from __future__ import annotations

import logging
import unicodedata
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from legesher_i18n.api.providers import openai_compat
from legesher_i18n.api.providers.anthropic import AnthropicProvider
from legesher_i18n.api.providers.cohere_aya import CohereAyaProvider
from legesher_i18n.api.providers.openai_compat import OpenAICompatProvider

WARNING_START = "PromptBuilder unavailable"
ANSWER = "definir"
CONTEXT = {"kind": "identifier"}

# One word per script. The last entry is longer than fifty characters.
SAMPLES = {
    "vocalised-arabic": "مُتَوَسِّط",
    "devanagari": "गिनती",
    "pointed-hebrew": "שָׁלוֹם",
    "sinhala-zwj": "ශ්‍රී",
    "longer-than-fifty": " ".join(["गिनती", "مُتَوَسِّط", "שָׁלוֹם", "ශ්‍රී"] * 3),
}
FRAGMENT_LENGTH = 3


def _spellings(piece: str) -> set[str]:
    """A piece as written and as the escapes a log line can carry instead."""
    return {
        piece,
        repr(piece)[1:-1],
        ascii(piece)[1:-1],
        piece.encode("unicode_escape").decode("ascii"),
    }


def _fragments(text: str) -> set[str]:
    """Every run of three characters of every word, in each spelling.

    The runs are cut from the word as written, composed and decomposed, and
    each run is then spelled out, so an escaped run is always three whole
    characters and never a few digits that any log line holds.
    """
    found: set[str] = set()
    for word in text.split():
        for form in {
            word,
            unicodedata.normalize("NFC", word),
            unicodedata.normalize("NFD", word),
        }:
            for start in range(max(1, len(form) - FRAGMENT_LENGTH + 1)):
                found |= _spellings(form[start : start + FRAGMENT_LENGTH])
    return found


def _record_text(record: logging.LogRecord) -> str:
    """Every field of the record, the formatted message included."""
    fields = dict(vars(record))
    fields["formatted"] = record.getMessage()
    return "\n".join(f"{name}={value!r}\n{value}" for name, value in fields.items())


def _pieces_in(records: list[logging.LogRecord], text: str) -> set[str]:
    whole = "\n".join(_record_text(record) for record in records)
    return {piece for piece in _fragments(text) if piece in whole}


async def _translate_with_anthropic(text: str):
    with patch("legesher_i18n.api.providers.anthropic.AsyncAnthropic"):
        provider = AnthropicProvider(api_key="placeholder")
    provider._prompt_builder = None
    response = MagicMock()
    response.content = [MagicMock(type="text", text=ANSWER)]
    response.usage = MagicMock(input_tokens=10, output_tokens=5)
    provider.client.messages.create = AsyncMock(return_value=response)
    return await provider.translate(text, "en", "es", context=CONTEXT)


async def _translate_with_cohere(text: str):
    provider = CohereAyaProvider(api_key="placeholder", model="placeholder-model")
    provider._prompt_builder = None
    response = MagicMock()
    response.message.content = [MagicMock(text=ANSWER)]
    client = MagicMock()
    client.chat = AsyncMock(return_value=response)
    with patch.object(provider, "_get_client", lambda: client):
        return await provider.translate(text, "en", "es", context=CONTEXT)


async def _translate_with_openai_compat(text: str):
    provider = OpenAICompatProvider(base_url="http://model.invalid/v1", model="m")
    provider._prompt_builder = None

    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": ANSWER}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    real_client = httpx.AsyncClient

    def client(**kwargs):
        return real_client(transport=httpx.MockTransport(answer), **kwargs)

    with patch.object(openai_compat.httpx, "AsyncClient", client):
        return await provider.translate(text, "en", "es", context=CONTEXT)


PROVIDERS = {
    "anthropic": _translate_with_anthropic,
    "cohere-aya": _translate_with_cohere,
    "openai-compat": _translate_with_openai_compat,
}


def test_the_search_finds_a_sample_printed_whole_cut_or_escaped() -> None:
    """The search these tests rely on can find what it looks for."""
    for text in SAMPLES.values():
        for shown in (text, text[:50], repr(text), ascii(text), text[:4]):
            record = logging.LogRecord(
                "probe",
                logging.WARNING,
                __file__,
                1,
                "translating '%s'",
                (shown,),
                None,
            )
            assert _pieces_in([record], text), shown
        clean = logging.LogRecord(
            "probe", logging.WARNING, __file__, 1, "translating %d", (len(text),), None
        )
        assert not _pieces_in([clean], text)


@pytest.mark.asyncio
@pytest.mark.parametrize("sample", list(SAMPLES), ids=list(SAMPLES))
@pytest.mark.parametrize("provider", list(PROVIDERS), ids=list(PROVIDERS))
async def test_the_warning_gives_the_length_and_not_the_text(
    provider: str, sample: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = SAMPLES[sample]

    with caplog.at_level(logging.DEBUG):
        result = await PROVIDERS[provider](text)

    assert result.text == ANSWER
    assert result.metadata["prompt_source"] == "legacy_fallback"

    warnings = [
        record
        for record in caplog.records
        if record.getMessage().startswith(WARNING_START)
    ]
    assert len(warnings) == 1, [record.getMessage() for record in caplog.records]
    message = warnings[0].getMessage()
    assert warnings[0].levelno == logging.WARNING
    assert f"{len(text)} characters" in message
    assert "(en->es)" in message
    assert "style guides NOT applied" in message

    assert not _pieces_in(caplog.records, text)
