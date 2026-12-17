"""LLM 可观测包装：记录调用次数、耗时与异常，不改变 LLMClient 契约。"""

import logging
from time import perf_counter
from typing import AsyncIterator

from app.llm.base import LLMClient
from app.observability import Metrics

logger = logging.getLogger(__name__)


class InstrumentedLLM:
    def __init__(self, inner: LLMClient, metrics: Metrics | None = None) -> None:
        self._inner = inner
        self._metrics = metrics
        self.name = inner.name

    async def ping(self) -> bool:
        return await self._inner.ping()

    async def complete(self, prompt: str, system: str | None = None) -> str:
        started_at = perf_counter()
        try:
            result = await self._inner.complete(prompt, system)
        except Exception as exc:
            self._observe("complete", prompt, started_at, ok=False)
            logger.exception("llm_call op=complete ok=false error=%s", exc)
            raise
        self._observe("complete", prompt, started_at, ok=True)
        return result

    async def stream(self, prompt: str, system: str | None = None) -> AsyncIterator[str]:
        started_at = perf_counter()
        try:
            async for chunk in self._inner.stream(prompt, system):
                yield chunk
        except Exception as exc:
            self._observe("stream", prompt, started_at, ok=False)
            logger.exception("llm_call op=stream ok=false error=%s", exc)
            raise
        self._observe("stream", prompt, started_at, ok=True)

    def _observe(self, operation: str, prompt: str, started_at: float, ok: bool) -> None:
        duration_ms = (
            self._metrics.observe_llm(started_at, ok) if self._metrics else (perf_counter() - started_at) * 1000
        )
        logger.info(
            "llm_call op=%s ok=%s prompt_chars=%s duration_ms=%.1f",
            operation,
            ok,
            len(prompt),
            duration_ms,
        )
