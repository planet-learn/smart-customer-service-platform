"""审批接入层：审批单查询与人工决定，决定了就用 resume 恢复被挂起的图。"""

from fastapi import APIRouter, HTTPException
from langgraph.types import Command
from pydantic import BaseModel

from app.deps import Deps
from app.orchestration.graph import build_graph
from app.repositories.approvals import PENDING


class DecisionRequest(BaseModel):
    operator: str = "human"


def build_approvals_router(deps: Deps) -> APIRouter:
    router = APIRouter()
    graph = build_graph(deps)

    @router.get("/api/approvals")
    async def list_approvals(status: str | None = None) -> dict:
        records = await deps.approvals.list(status)
        return {"items": [record.to_dict() for record in records]}

    @router.get("/api/approvals/{approval_id}")
    async def get_approval(approval_id: str) -> dict:
        record = await deps.approvals.get(approval_id)
        if record is None:
            raise HTTPException(status_code=404, detail="审批单不存在")
        return {**record.to_dict(), "audit": await deps.approvals.audit(approval_id)}

    @router.post("/api/approvals/{approval_id}/approve")
    async def approve(approval_id: str, payload: DecisionRequest | None = None) -> dict:
        return await _decide(deps, graph, approval_id, "approve", _operator(payload))

    @router.post("/api/approvals/{approval_id}/reject")
    async def reject(approval_id: str, payload: DecisionRequest | None = None) -> dict:
        return await _decide(deps, graph, approval_id, "reject", _operator(payload))

    @router.post("/api/approvals/{approval_id}/cancel")
    async def cancel(approval_id: str, payload: DecisionRequest | None = None) -> dict:
        return await _decide(deps, graph, approval_id, "cancel", _operator(payload))

    return router


def _operator(payload: DecisionRequest | None) -> str:
    return payload.operator if payload else "human"


async def _decide(deps: Deps, graph, approval_id: str, decision: str, operator: str) -> dict:
    record = await deps.approvals.get(approval_id)
    if record is None:
        raise HTTPException(status_code=404, detail="审批单不存在")
    if record.status != PENDING:
        raise HTTPException(status_code=409, detail=f"审批单当前状态为 {record.status}，无法再次处理")
    config = {"configurable": {"thread_id": record.session_id}}
    result = await graph.ainvoke(Command(resume={"decision": decision, "operator": operator}), config)
    if isinstance(result, dict) and result.get("reply"):
        await deps.memory.append_assistant(record.session_id, result["reply"])
    updated = await deps.approvals.get(approval_id)
    return {**updated.to_dict(), "audit": await deps.approvals.audit(approval_id)}
