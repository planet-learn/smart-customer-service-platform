"""审批仓储：审批单状态机 + 审计留痕，本机兜底为内存实现。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

PENDING = "pending"
APPROVED = "approved"
EXECUTED = "executed"
REJECTED = "rejected"
ROLLED_BACK = "rolled_back"
CANCELLED = "cancelled"

ALLOWED_TRANSITIONS: dict[str, tuple[str, ...]] = {
    PENDING: (APPROVED, REJECTED, CANCELLED),
    APPROVED: (EXECUTED,),
    REJECTED: (ROLLED_BACK,),
}


@dataclass
class ApprovalRecord:
    id: str
    kind: str
    order_no: str
    amount: float
    reason: str
    session_id: str
    intent: str = ""
    slots: dict = field(default_factory=dict)
    status: str = PENDING
    previous_status: str = ""
    result_note: str = ""
    created_at: str = ""
    updated_at: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "kind": self.kind,
            "intent": self.intent,
            "order_no": self.order_no,
            "slots": self.slots,
            "amount": self.amount,
            "reason": self.reason,
            "session_id": self.session_id,
            "status": self.status,
            "previous_status": self.previous_status,
            "result_note": self.result_note,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass(frozen=True)
class AuditEntry:
    approval_id: str
    from_status: str
    to_status: str
    operator: str
    at: str
    note: str = ""

    def to_dict(self) -> dict:
        return {
            "approval_id": self.approval_id,
            "from_status": self.from_status,
            "to_status": self.to_status,
            "operator": self.operator,
            "at": self.at,
            "note": self.note,
        }


class InMemoryApprovalRepository:
    def __init__(self, clock=None) -> None:
        self._records: dict[str, ApprovalRecord] = {}
        self._audit: list[AuditEntry] = []
        self._sequence = 0
        self._clock = clock or (lambda: datetime.now().isoformat(timespec="seconds"))

    async def create(
        self,
        kind: str,
        order_no: str,
        amount: float,
        reason: str,
        session_id: str,
        previous_status: str = "",
        intent: str = "",
        slots: dict | None = None,
    ) -> ApprovalRecord:
        self._sequence += 1
        now = self._clock()
        record = ApprovalRecord(
            id=f"AP-{self._sequence:04d}",
            kind=kind,
            order_no=order_no.upper(),
            amount=float(amount),
            reason=reason,
            session_id=session_id,
            intent=intent or kind,
            slots=dict(slots or {}),
            previous_status=previous_status,
            created_at=now,
            updated_at=now,
        )
        self._records[record.id] = record
        self._audit.append(AuditEntry(record.id, "", PENDING, "system", now, "提交人工审核"))
        return record

    async def get(self, approval_id: str) -> ApprovalRecord | None:
        return self._records.get(approval_id)

    async def list(self, status: str | None = None) -> list[ApprovalRecord]:
        records = list(self._records.values())
        return [record for record in records if status is None or record.status == status]

    async def audit(self, approval_id: str) -> list[AuditEntry]:
        return [entry for entry in self._audit if entry.approval_id == approval_id]

    async def transition(self, approval_id: str, to_status: str, operator: str, note: str = "") -> ApprovalRecord:
        record = self._records.get(approval_id)
        if record is None:
            raise ValueError(f"审批单不存在：{approval_id}")
        if to_status not in ALLOWED_TRANSITIONS.get(record.status, ()):
            raise ValueError(f"非法状态迁移：{record.status} → {to_status}")
        now = self._clock()
        self._audit.append(AuditEntry(record.id, record.status, to_status, operator, now, note))
        record.status = to_status
        record.updated_at = now
        if note:
            record.result_note = note
        return record
