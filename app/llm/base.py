"""LLM 接口抽象。"""

from typing import AsyncIterator, Protocol


class LLMClient(Protocol):
    """LLM 客户端契约：默认 stub 实现，生产可切 OpenAI 兼容接口。"""

    name: str

    async def ping(self) -> bool:
        """依赖可用性探活。"""
        ...

    async def complete(self, prompt: str, system: str | None = None) -> str:
        """一次性返回完整答复。"""
        ...

    def stream(self, prompt: str, system: str | None = None) -> AsyncIterator[str]:
        """流式返回答复片段。"""
        ...
