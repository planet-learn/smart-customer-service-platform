"""聊天接入层：只负责 SSE 帧与图调用，不含任何领域逻辑。"""

import json
from uuid import uuid4

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.deps import Deps
from app.orchestration.graph import build_graph


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    user_id: str | None = None


def build_chat_router(deps: Deps) -> APIRouter:
    router = APIRouter()
    graph = build_graph(deps)

    @router.post("/api/chat")
    async def chat(payload: ChatRequest) -> StreamingResponse:
        session_id = payload.session_id or f"sess-{uuid4().hex[:12]}"
        config = {"configurable": {"thread_id": session_id}}
        history = await deps.memory.history(session_id)
        summary = await deps.memory.summary(session_id)
        if not history and not summary and payload.user_id:
            recalled = await deps.memory.recall(payload.user_id, 1)
            if recalled:
                summary = f"历史会话摘要：{recalled[0]['summary']}"
        graph_input = {
            "messages": [*history, {"role": "user", "content": payload.message}],
            "session_id": session_id,
            "user_id": payload.user_id or "",
            "summary": summary,
        }

        async def events():
            values = await graph.ainvoke(graph_input, config)
            if values.get("reply"):
                await deps.memory.record_turn(
                    session_id, payload.user_id or "", payload.message, values["reply"]
                )
            handoff = values.get("handoff")
            if handoff:
                yield _frame("handoff", handoff)
            approval = values.get("pending_approval")
            if approval:
                yield _frame("approval", approval)
            for card in values.get("cards", []):
                yield _frame("card", card)
            for citation in values.get("citations", []):
                yield _frame("citation", citation)
            chunks = _chunks(values.get("reply", ""))
            deps.metrics.inc("stream_chunks", len(chunks))
            deps.metrics.inc("stream_chars", len(values.get("reply", "")))
            for chunk in chunks:
                yield _frame("token", {"text": chunk})
            yield _frame("done", _done_payload(values, session_id))

        return StreamingResponse(events(), media_type="text/event-stream")

    return router


def _chunks(text: str, size: int = 4) -> list[str]:
    return [text[index:index + size] for index in range(0, len(text), size)]


def _frame(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _done_payload(values: dict, session_id: str) -> dict:
    return {
        "session_id": session_id,
        "intent": values.get("intent"),
        "urgency": values.get("urgency", "normal"),
        "resolved_query": values.get("resolved_query", ""),
        "missing_slots": values.get("missing_slots", []),
        "slots": values.get("slots", {}),
        "clarify_turns": values.get("clarify_turns", 0),
        "routed_to": values.get("routed_to"),
        "fast_path": values.get("fast_path"),
        "handoff_reason": values.get("handoff_reason"),
        "citations": values.get("citations", []),
        "pending_approval": values.get("pending_approval"),
        "errors": values.get("errors", []),
    }
