"""依赖容器：LLM、仓储、记忆、检查点器全部由此注入，缺省走本地兜底实现。"""

from dataclasses import dataclass, field

from app.llm.base import LLMClient
from app.llm.stub import StubLLM


@dataclass
class Deps:
    llm: LLMClient = field(default_factory=StubLLM)

    async def dependency_health(self) -> dict[str, dict[str, object]]:
        return {"llm": {"name": self.llm.name, "available": await self.llm.ping()}}
