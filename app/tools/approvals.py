"""审批工具：资金/履约动作一律先建审批单，由人工决定后执行。"""

from typing import Any

from app.tools.registry import ToolRegistry

CREATE_APPROVAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "description": "动作类型：refund / reship / compensation"},
        "order_no": {"type": "string", "description": "订单号"},
        "amount": {"type": "number", "description": "涉及金额，无金额动作填 0"},
        "reason": {"type": "string", "description": "申请原因（用户原话）"},
        "session_id": {"type": "string", "description": "会话标识，用于审批后恢复图执行"},
        "intent": {"type": "string", "description": "触发审批的意图"},
        "slots": {"type": "object", "description": "触发审批时的槽位快照"},
    },
    "required": ["kind", "order_no", "amount", "reason"],
}


def register_approval_tools(registry: ToolRegistry, approvals: Any) -> None:
    @registry.register("create_approval", "创建人工审批单，资金与履约动作必须先经审批", CREATE_APPROVAL_SCHEMA)
    async def create_approval(
        kind: str,
        order_no: str,
        amount: float,
        reason: str,
        session_id: str = "",
        intent: str = "",
        slots: dict | None = None,
    ):
        record = await approvals.create(kind, order_no, amount, reason, session_id, intent, slots)
        return record.to_dict()
