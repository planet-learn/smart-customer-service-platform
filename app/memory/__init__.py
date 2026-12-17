"""记忆模块装配：默认本地兜底，启动时按配置尝试接入 Redis 与 PostgreSQL。"""

import logging

from app.config import Settings
from app.llm.base import LLMClient
from app.memory.long_term import PostgresLongTermMemory, SQLiteLongTermMemory
from app.memory.service import MemoryService
from app.memory.short_term import InMemoryShortTermMemory, RedisShortTermMemory

logger = logging.getLogger(__name__)


def build_memory(llm: LLMClient, settings: Settings) -> MemoryService:
    return MemoryService(
        short_term=InMemoryShortTermMemory(),
        long_term=SQLiteLongTermMemory(settings.memory_db_path),
        llm=llm,
        window_turns=settings.memory_window_turns,
        summary_every_turns=settings.memory_summary_every_turns,
        idle_seconds=settings.memory_idle_seconds,
    )


async def upgrade_memory(memory: MemoryService, settings: Settings) -> None:
    """按配置尝试远程后端，任一失败保持本地实现，不阻断启动。"""
    if settings.redis_url:
        redis_backend = await RedisShortTermMemory.connect(settings.redis_url)
        if redis_backend is not None:
            memory.use_short_term(redis_backend)
            logger.info("memory_short_term_backend redis")
        else:
            logger.warning("redis_unavailable_fallback_in_memory")
    if settings.postgres_dsn:
        postgres_backend = await PostgresLongTermMemory.connect(settings.postgres_dsn)
        if postgres_backend is not None:
            memory.use_long_term(postgres_backend)
            logger.info("memory_long_term_backend postgres")
        else:
            logger.warning("postgres_unavailable_fallback_sqlite")


__all__ = ["build_memory", "upgrade_memory", "MemoryService"]
