"""确定性 stub LLM：无模型 Key 时保证链路可跑、评测可复现。"""

from typing import AsyncIterator

from app.llm.base import LLMClient


class StubLLM(LLMClient):
    name = "stub"

    async def ping(self) -> bool:
        return True

    async def complete(self, prompt: str, system: str | None = None) -> str:
        chunks = [chunk async for chunk in self.stream(prompt, system)]
        return "".join(chunks)

    async def stream(self, prompt: str, system: str | None = None) -> AsyncIterator[str]:
        for char in self._answer(prompt):
            yield char

    def _answer(self, prompt: str) -> str:
        return f"（stub）已收到：{prompt}"
