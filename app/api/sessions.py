"""会话查询接口：返回会话历史、摘要、当前意图与待审批单。"""

from fastapi import APIRouter

from app.deps import Deps
from app.orchestration.graph import build_graph


def build_sessions_router(deps: Deps) -> APIRouter:
    router = APIRouter()
    graph = build_graph(deps)

    @router.get("/api/sessions/{session_id}")
    async def get_session(session_id: str) -> dict:
        snapshot = await graph.aget_state({"configurable": {"thread_id": session_id}})
        values = snapshot.values or {}
        messages = await deps.memory.history(session_id) or list(values.get("messages", []))
        return {
            "session_id": session_id,
            "messages": messages,
            "summary": await deps.memory.summary(session_id),
            "intent": values.get("intent"),
            "slots": values.get("slots", {}),
            "pending_approval": values.get("pending_approval"),
            "errors": values.get("errors", []),
        }

    return router
