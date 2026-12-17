"""静态页面路由：客服聊天页与人工审批台，页面文件放在 app/web 下。"""

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def build_pages_router() -> APIRouter:
    router = APIRouter()

    @router.get("/", response_class=HTMLResponse)
    async def chat_page() -> HTMLResponse:
        return HTMLResponse(_read("chat.html"))

    @router.get("/human", response_class=HTMLResponse)
    async def human_page() -> HTMLResponse:
        return HTMLResponse(_read("human.html"))

    return router


def _read(name: str) -> str:
    return (WEB_DIR / name).read_text(encoding="utf-8")
