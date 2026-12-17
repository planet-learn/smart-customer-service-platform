"""记忆服务：滑动窗口、摘要压缩、闲置结束与长期归档的编排。"""

import logging
import time

from app.llm.base import LLMClient
from app.memory.base import LongTermMemory, SessionSnapshot, ShortTermMemory

logger = logging.getLogger(__name__)

SUMMARY_SYSTEM = "你是客服会话摘要器，只输出不超过 80 字的中文摘要，不要解释。"

PREFERENCE_RULES: tuple[tuple[str, str], ...] = (
    ("退款", "关注退款与售后资金类问题"),
    ("赔付", "关注赔付标准"),
    ("补发", "关注补发流程"),
    ("物流", "关注物流时效"),
    ("订单", "关注订单状态"),
)

DEFAULT_PREFERENCES = "暂无明显偏好"


class MemoryService:
    """短期窗口 + 摘要压缩 + 长期归档，全部通过接口访问后端。"""

    def __init__(
        self,
        short_term: ShortTermMemory,
        long_term: LongTermMemory,
        llm: LLMClient,
        window_turns: int = 10,
        summary_every_turns: int = 10,
        idle_seconds: float = 300.0,
        clock=time.time,
    ) -> None:
        self._short = short_term
        self._long = long_term
        self._llm = llm
        self._window_turns = window_turns
        self._summary_every_turns = summary_every_turns
        self._idle_seconds = idle_seconds
        self._clock = clock

    def use_short_term(self, backend: ShortTermMemory) -> None:
        self._short = backend

    def use_long_term(self, backend: LongTermMemory) -> None:
        self._long = backend

    async def backend_info(self) -> dict[str, object]:
        return {
            "short_term": self._short.name,
            "long_term": self._long.name,
            "window_turns": self._window_turns,
            "summary_every_turns": self._summary_every_turns,
            "idle_seconds": self._idle_seconds,
        }

    async def history(self, session_id: str) -> list[dict[str, str]]:
        snapshot = await self._short.load(session_id)
        return list(snapshot.messages) if snapshot else []

    async def summary(self, session_id: str) -> str:
        snapshot = await self._short.load(session_id)
        return snapshot.summary if snapshot else ""

    async def recall(self, user_id: str, limit: int = 5) -> list[dict]:
        return await self._long.recall(user_id, limit)

    async def record_turn(
        self, session_id: str, user_id: str, user_text: str, assistant_text: str
    ) -> SessionSnapshot:
        snapshot = await self._short.load(session_id) or SessionSnapshot(session_id=session_id)
        if user_id:
            snapshot.user_id = user_id
        snapshot.messages.append({"role": "user", "content": user_text})
        if assistant_text:
            snapshot.messages.append({"role": "assistant", "content": assistant_text})
        snapshot.turn_count += 1
        snapshot.last_active = self._clock()
        snapshot.messages = snapshot.messages[-self._window_turns * 2:]
        if snapshot.turn_count % self._summary_every_turns == 0:
            snapshot.summary = await self._compress(snapshot)
            logger.info("memory_summary session=%s turns=%s", session_id, snapshot.turn_count)
        await self._short.save(snapshot, self._idle_seconds)
        return snapshot

    async def append_assistant(self, session_id: str, text: str) -> None:
        """审批恢复等旁路流程产生的答复也要进入短期历史。"""
        snapshot = await self._short.load(session_id) or SessionSnapshot(session_id=session_id)
        snapshot.messages = [*snapshot.messages, {"role": "assistant", "content": text}][-self._window_turns * 2:]
        snapshot.last_active = self._clock()
        await self._short.save(snapshot, self._idle_seconds)

    async def close_session(self, session_id: str) -> str | None:
        snapshot = await self._short.load(session_id)
        if snapshot is None:
            return None
        summary = snapshot.summary
        if not summary and snapshot.messages:
            summary = await self._compress(snapshot)
        await self._long.save(session_id, snapshot.user_id, summary, extract_preferences(snapshot.messages))
        await self._short.drop(session_id)
        logger.info("memory_session_closed session=%s turns=%s", session_id, snapshot.turn_count)
        return summary

    async def sweep_idle(self) -> list[str]:
        closed: list[str] = []
        for session_id in await self._short.idle_session_ids(self._clock(), self._idle_seconds):
            if await self.close_session(session_id) is not None:
                closed.append(session_id)
        return closed

    async def _compress(self, snapshot: SessionSnapshot) -> str:
        transcript = "\n".join(f"{item['role']}: {item['content']}" for item in snapshot.messages)
        prompt = f"已有摘要：{snapshot.summary or '无'}\n最近对话：\n{transcript}"
        summary = (await self._llm.complete(prompt, system=SUMMARY_SYSTEM)).strip()
        return summary or snapshot.summary


def extract_preferences(messages: list[dict[str, str]]) -> str:
    text = "".join(item["content"] for item in messages if item["role"] == "user")
    matched = [label for keyword, label in PREFERENCE_RULES if keyword in text]
    return "、".join(dict.fromkeys(matched)) or DEFAULT_PREFERENCES
