"""应用装配入口：这是全项目唯一的测试缝。"""

from fastapi import FastAPI

from app.api.chat import build_chat_router
from app.config import Settings
from app.deps import Deps


def create_app(settings: Settings | None = None, deps: Deps | None = None) -> FastAPI:
    resolved_settings = settings or Settings.from_env()
    resolved_deps = deps or Deps()

    app = FastAPI(title="智能客服中台", version="0.1.0")
    app.state.settings = resolved_settings
    app.state.deps = resolved_deps

    @app.get("/health")
    async def health() -> dict[str, object]:
        return {
            "status": "ok",
            "mode": resolved_settings.mode,
            "dependencies": await resolved_deps.dependency_health(),
        }

    app.include_router(build_chat_router(resolved_deps))
    return app
