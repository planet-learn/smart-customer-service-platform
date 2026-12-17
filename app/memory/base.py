"""记忆接口：短期窗口与长期归档均为可替换实现，缺依赖时由本地兜底接管。"""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class SessionSnapshot:
    """一次会话的记忆快照，短期存储整体读写，避免适配器感知业务字段。"""

    session_id: str
    user_id: str = ""
    summary: str = ""
    messages: list[dict[str, str]] = field(default_factory=list)
    turn_count: int = 0
    last_active: float = 0.0

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "user_id": self.user_id,
            "summary": self.summary,
            "messages": self.messages,
            "turn_count": self.turn_count,
            "last_active": self.last_active,
        }

    @classmethod
    def from_dict(cls, payload: dict) -> "SessionSnapshot":
        return cls(
            session_id=payload.get("session_id", ""),
            user_id=payload.get("user_id", ""),
            summary=payload.get("summary", ""),
            messages=list(payload.get("messages", [])),
            turn_count=int(payload.get("turn_count", 0)),
            last_active=float(payload.get("last_active", 0.0)),
        )


class ShortTermMemory(Protocol):
    name: str

    async def load(self, session_id: str) -> SessionSnapshot | None: ...

    async def save(self, snapshot: SessionSnapshot, ttl_seconds: float) -> None: ...

    async def drop(self, session_id: str) -> None: ...

    async def idle_session_ids(self, now: float, idle_seconds: float) -> list[str]: ...


class LongTermMemory(Protocol):
    name: str

    async def save(
        self, session_id: str, user_id: str, summary: str, preferences: str
    ) -> None: ...

    async def recall(self, user_id: str, limit: int = 5) -> list[dict]: ...
