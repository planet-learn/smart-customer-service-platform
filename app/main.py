"""应用装配入口：这是全项目唯一的测试缝。"""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

from app.api.approvals import build_approvals_router
from app.api.chat import build_chat_router
from app.api.pages import build_pages_router
from app.api.sessions import build_sessions_router
from app.config import Settings
from app.deps import Deps
from app.memory import upgrade_memory

logger = logging.getLogger(__name__)


async def _sweep_loop(memory, interval_seconds: float) -> None:
    """闲置会话清理：按固定间隔把超过闲置阈值的会话归档并释放。"""
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            closed = await memory.sweep_idle()
        except Exception:  # 清理失败不能拖垮服务
            logger.exception("memory_sweep_failed")
            continue
        if closed:
            logger.info("memory_sessions_closed %s", closed)


def create_app(settings: Settings | None = None, deps: Deps | None = None) -> FastAPI:
    resolved_settings = settings or Settings.from_env()
    resolved_deps = deps or Deps()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await upgrade_memory(resolved_deps.memory, resolved_settings)
        task = asyncio.create_task(
            _sweep_loop(resolved_deps.memory, resolved_settings.memory_sweep_interval_seconds)
        )
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    app = FastAPI(title="智能客服中台", version="0.1.0", lifespan=lifespan)
    app.state.settings = resolved_settings
    app.state.deps = resolved_deps

    @app.get("/health")
    async def health() -> dict[str, object]:
        return {
            "status": "ok",
            "mode": resolved_settings.mode,
            "dependencies": await resolved_deps.dependency_health(),
        }

    @app.get("/metrics")
    async def metrics() -> dict:
        return resolved_deps.metrics.snapshot()

    app.include_router(build_pages_router())
    app.include_router(build_chat_router(resolved_deps))
    app.include_router(build_sessions_router(resolved_deps))
    app.include_router(build_approvals_router(resolved_deps))
    return app


app = create_app()
