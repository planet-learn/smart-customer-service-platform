"""审批模块：审批服务与受控执行器。"""

from app.approvals.executor import SimulatedExecutor
from app.approvals.service import ApprovalService

__all__ = ["ApprovalService", "SimulatedExecutor"]
