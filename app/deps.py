"""依赖容器：LLM、检查点器、仓储、记忆全部由此注入，缺省走本地兜底实现。"""

from dataclasses import dataclass, field
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver

from app.approvals import ApprovalService, SimulatedExecutor
from app.config import Settings
from app.llm.base import LLMClient
from app.llm.stub import StubLLM
from app.memory import build_memory
from app.repositories.after_sale import InMemoryAfterSaleRepository
from app.repositories.approvals import InMemoryApprovalRepository
from app.repositories.knowledge import InMemoryKnowledgeRepository
from app.repositories.logistics import InMemoryLogisticsRepository
from app.repositories.orders import InMemoryOrderRepository


@dataclass
class Deps:
    llm: LLMClient = field(default_factory=StubLLM)
    checkpointer: Any = field(default_factory=InMemorySaver)
    orders: Any = field(default_factory=InMemoryOrderRepository)
    logistics: Any = field(default_factory=InMemoryLogisticsRepository)
    knowledge: Any = field(default_factory=InMemoryKnowledgeRepository)
    after_sale: Any = field(default_factory=InMemoryAfterSaleRepository)
    approvals: Any = None
    memory: Any = None

    def __post_init__(self) -> None:
        if self.approvals is None:
            self.approvals = ApprovalService(InMemoryApprovalRepository(), SimulatedExecutor(self.after_sale))
        if self.memory is None:
            self.memory = build_memory(self.llm, Settings.from_env())

    async def dependency_health(self) -> dict[str, dict[str, object]]:
        return {
            "llm": {"name": self.llm.name, "available": await self.llm.ping()},
            "memory": await self.memory.backend_info(),
        }
