"""Backend adapter bridging async TranslationCoordinator to sync TextTranslationBackend.

This module provides the ProviderBackendAdapter that wraps the async
TranslationCoordinator into the synchronous TextTranslationBackend protocol
defined in legesher-core. This allows any TranslationProvider to be used
as an LLM backend for full code translation.
"""

import asyncio
import concurrent.futures
import logging
from typing import Any

from .coordinator import TranslationCoordinator

logger = logging.getLogger(__name__)

# Shared thread pool for running async coroutines from sync contexts
# Cached to avoid creating a new pool per call
_THREAD_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=2)


def _run_async(coro):
    """Run an async coroutine synchronously, handling existing event loops."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop is not None and loop.is_running():
        # We're inside an existing event loop — use shared thread pool
        future = _THREAD_POOL.submit(asyncio.run, coro)
        return future.result()
    else:
        return asyncio.run(coro)


class ProviderBackendAdapter:
    """Adapts async TranslationCoordinator to sync TextTranslationBackend.

    This adapter implements the TextTranslationBackend protocol from
    legesher-core, allowing any configured TranslationProvider to be
    used as an LLM backend for the LLMTranslator.

    The adapter handles the async-to-sync conversion, event loop
    detection, and batch translation coordination.

    Example:
        >>> from legesher_i18n.api import TranslationCoordinator
        >>> from legesher_i18n.api.providers import AnthropicProvider
        >>>
        >>> coordinator = TranslationCoordinator(
        ...     providers=[AnthropicProvider(api_key="...")],
        ... )
        >>> backend = ProviderBackendAdapter(coordinator)
        >>>
        >>> # Use with LLMTranslator
        >>> from legesher_core import create_translator
        >>> translator = create_translator("python", kw_map, bi_map, backend=backend)
    """

    def __init__(
        self,
        coordinator: TranslationCoordinator,
        preferred_provider: str | None = None,
    ) -> None:
        """Initialize the adapter.

        Args:
            coordinator: Configured TranslationCoordinator with providers
            preferred_provider: Optional provider name to prefer
        """
        self._coordinator = coordinator
        self._preferred_provider = preferred_provider
        self._failures: list[str] = []

    def take_failures(self) -> list[str]:
        """Why items came back untranslated since the last call, and clear it.

        Each distinct reason appears once, in the order first seen, so a
        caller can say why a translation kept the original text (for example
        ``Base style guide not found: .../python.yml``).
        """
        failures, self._failures = self._failures, []
        return failures

    def _record_failure(self, reason: str) -> None:
        if reason not in self._failures:
            self._failures.append(reason)

    def _answer(self, result: Any) -> str | None:
        """The translated text of one result, or ``None`` when it failed."""
        if result.text and result.provider != "error":
            return result.text
        reason = (getattr(result, "metadata", None) or {}).get("error")
        self._record_failure(reason or "the provider returned no text")
        return None

    def translate_text(
        self,
        text: str,
        source_lang: str,
        target_lang: str,
        context: dict[str, Any] | None = None,
    ) -> str:
        """Translate a single piece of text synchronously.

        Wraps the async coordinator.translate() call.
        """
        result = _run_async(
            self._coordinator.translate(
                text=text,
                source_lang=source_lang,
                target_lang=target_lang,
                preferred_provider=self._preferred_provider,
                context=context,
            )
        )
        return result.text

    def translate_batch(
        self,
        items: list[dict[str, Any]],
        source_lang: str,
        target_lang: str,
    ) -> list[str | None]:
        """Translate a batch of items synchronously.

        CORE-1805: context-carrying items (glossary, kind, role — i.e.
        every item in the LLMTranslator flow) go through the coordinator's
        batch-with-context API, which issues O(batches) provider calls via
        ``PromptBuilder.build_identifier_prompt(identifiers=[...])`` /
        ``build_text_prompt(texts=[...])`` instead of the old one call per
        item. Context-free items keep the coordinator's plain batch API.

        An item that could not be translated comes back as ``None``, never as
        its original text, and the reason is kept for :meth:`take_failures`.
        Returning the original made a failed run look like a model that chose
        to keep every name, and the translator then stored each name as its
        own translation.
        """
        # Context-free items use the plain batch path.
        has_prompt_context = any(
            item.get("context", {}).get("glossary")
            or item.get("context", {}).get("kind")
            or item.get("context", {}).get("role")
            for item in items
        )

        if not has_prompt_context:
            texts = [item["text"] for item in items]
            results = _run_async(
                self._coordinator.translate_batch(
                    texts=texts,
                    source_lang=source_lang,
                    target_lang=target_lang,
                )
            )
            return [self._answer(r) for r in results]

        # Batched context path: ONE coordinator call for the whole batch.
        try:
            results = _run_async(
                self._coordinator.translate_batch_with_context(
                    items,
                    source_lang=source_lang,
                    target_lang=target_lang,
                    preferred_provider=self._preferred_provider,
                )
            )
        except Exception as e:
            logger.warning(
                "Batch translation failed for %d items (%s->%s): %s",
                len(items),
                source_lang,
                target_lang,
                e,
            )
            self._record_failure(str(e) or type(e).__name__)
            return [None] * len(items)

        return [self._answer(result) for result in results]
