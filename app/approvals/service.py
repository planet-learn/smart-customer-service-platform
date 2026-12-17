"""审批服务：创建审批单、按人工决定推进状态机并驱动模拟执行器。"""

from __future__ import annotations

from app.repositories.approvals import (
    APPROVED,
    CANCELLED,
    EXECUTED,
    PENDING,
    REJECTED,
    ROLLED_BACK,
    ApprovalRecord,
)
from app.approvals.executor import KIND_LABELS


class ApprovalService:
    def __init__(self, repository, executor, metrics=None) -> None:
        self._repository = repository
        self._executor = executor
        self._metrics = metrics

    async def create(
        self,
        kind: str,
        order_no: str,
        amount: float,
        reason: str,
        session_id: str = "",
        intent: str = "",
        slots: dict | None = None,
    ) -> ApprovalRecord:
        previous_status = await self._executor.current_status(order_no)
        record = await self._repository.create(
            kind, order_no, amount, reason, session_id, previous_status, intent, slots
        )
        self._inc("approvals_created")
        return record

    async def get(self, approval_id: str) -> ApprovalRecord | None:
        return await self._repository.get(approval_id)

    async def list(self, status: str | None = None) -> list[ApprovalRecord]:
        return await self._repository.list(status)

    async def audit(self, approval_id: str) -> list[dict]:
        return [entry.to_dict() for entry in await self._repository.audit(approval_id)]

    async def resolve(self, approval_id: str, decision: str, operator: str = "human") -> dict:
        record = await self._repository.get(approval_id)
        if record is None:
            return {"status": "", "reply": "没有找到这张审批单，请确认审批单号。", "errors": ["approval_not_found"]}
        if record.status != PENDING:
            return {
                "status": record.status,
                "reply": f"审批单 {approval_id} 当前状态「{record.status}」，无需重复处理。",
                "errors": [],
            }
        result = await self._advance(record, decision, operator)
        self._inc(f"approvals_resolved:{result['status']}")
        return result

    async def _advance(self, record: ApprovalRecord, decision: str, operator: str) -> dict:
        approval_id = record.id
        if decision == "approve":
            await self._repository.transition(approval_id, APPROVED, operator)
            applied = await self._executor.execute(record)
            await self._repository.transition(approval_id, EXECUTED, "system", note=f"业务状态更新为 {applied}")
            return {
                "status": EXECUTED,
                "reply": f"审批单 {approval_id} 已批准，{KIND_LABELS.get(record.kind, '售后')}动作已执行（模拟），"
                f"售后单状态更新为「{applied}」。",
                "errors": [],
            }
        if decision == "reject":
            await self._repository.transition(approval_id, REJECTED, operator)
            restored = await self._executor.rollback(record)
            await self._repository.transition(approval_id, ROLLED_BACK, "system", note=f"业务状态回滚为 {restored}")
            return {
                "status": ROLLED_BACK,
                "reply": f"审批单 {approval_id} 已驳回，业务状态已回滚至申请前的「{restored}」。",
                "errors": [],
            }
        await self._repository.transition(approval_id, CANCELLED, operator)
        return {
            "status": CANCELLED,
            "reply": f"审批单 {approval_id} 已取消，未执行任何资金动作。",
            "errors": [],
        }

    def _inc(self, name: str) -> None:
        if self._metrics is not None:
            self._metrics.inc(name)
