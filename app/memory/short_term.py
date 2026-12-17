"""短期记忆实现：Redis 优先，缺依赖或连接失败自动退化到进程内 LRU + TTL。"""

import json
from collections import OrderedDict

from app.memory.base import SessionSnapshot


class InMemoryShortTermMemory:
    """进程内兜底：LRU 控制内存上限，闲置判定交给记忆服务统一决策。"""

    name = "in-memory"

    def __init__(self, max_sessions: int = 1000) -> None:
        self._sessions: OrderedDict[str, SessionSnapshot] = OrderedDict()
        self._max_sessions = max_sessions

    async def load(self, session_id: str) -> SessionSnapshot | None:
        snapshot = self._sessions.get(session_id)
        if snapshot is None:
            return None
        self._sessions.move_to_end(session_id)
        return snapshot

    async def save(self, snapshot: SessionSnapshot, ttl_seconds: float) -> None:
        self._sessions[snapshot.session_id] = snapshot
        self._sessions.move_to_end(snapshot.session_id)
        while len(self._sessions) > self._max_sessions:
            self._sessions.popitem(last=False)

    async def drop(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)

    async def idle_session_ids(self, now: float, idle_seconds: float) -> list[str]:
        return [
            session_id
            for session_id, snapshot in self._sessions.items()
            if now - snapshot.last_active >= idle_seconds
        ]


class RedisShortTermMemory:
    """Redis 实现：每个会话一个带 TTL 的 JSON 键。"""

    name = "redis"

    def __init__(self, client, prefix: str = "customer-service:session:") -> None:
        self._client = client
        self._prefix = prefix

    @classmethod
    async def connect(cls, url: str) -> "RedisShortTermMemory | None":
        try:
            from redis.asyncio import Redis
        except ImportError:
            return None
        client = Redis.from_url(url, decode_responses=True)
        try:
            await client.ping()
        except Exception:
            await client.aclose()
            return None
        return cls(client)

    def _key(self, session_id: str) -> str:
        return f"{self._prefix}{session_id}"

    async def load(self, session_id: str) -> SessionSnapshot | None:
        raw = await self._client.get(self._key(session_id))
        return SessionSnapshot.from_dict(json.loads(raw)) if raw else None

    async def save(self, snapshot: SessionSnapshot, ttl_seconds: float) -> None:
        await self._client.set(
            self._key(snapshot.session_id),
            json.dumps(snapshot.to_dict(), ensure_ascii=False),
            ex=max(1, int(ttl_seconds)),
        )

    async def drop(self, session_id: str) -> None:
        await self._client.delete(self._key(session_id))

    async def idle_session_ids(self, now: float, idle_seconds: float) -> list[str]:
        """Redis 用 TTL 负责过期，这里把剩余存活时间不足的键交给清理流程。"""
        ids: list[str] = []
        async for key in self._client.scan_iter(match=f"{self._prefix}*", count=100):
            ttl = await self._client.ttl(key)
            if ttl is not None and 0 <= ttl <= idle_seconds:
                ids.append(key[len(self._prefix):])
        return ids
