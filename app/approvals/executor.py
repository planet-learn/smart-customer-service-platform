"""受控模拟执行器：不改动真实资金通道，只更新售后单状态并留痕。"""

from app.repositories.after_sale import NO_RECORD_STATUS

KIND_LABELS = {"refund": "退款", "reship": "补发", "compensation": "赔付"}


class SimulatedExecutor:
    def __init__(self, after_sale) -> None:
        self._after_sale = after_sale

    async def current_status(self, order_no: str) -> str:
        record = await self._after_sale.get(order_no)
        return record.status if record else NO_RECORD_STATUS

    async def execute(self, approval) -> str:
        status = f"{KIND_LABELS.get(approval.kind, '售后')}已执行（模拟）"
        await self._after_sale.apply(approval.order_no, status, approval.kind)
        return status

    async def rollback(self, approval) -> str:
        if approval.previous_status == NO_RECORD_STATUS:
            await self._after_sale.remove(approval.order_no)
        else:
            await self._after_sale.apply(approval.order_no, approval.previous_status, approval.kind)
        return approval.previous_status
