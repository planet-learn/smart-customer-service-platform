"""售后仓储：本机兜底为内存实现，Agent 只读；状态变更只由审批执行器触发。"""

from dataclasses import dataclass, replace
from datetime import datetime

NO_RECORD_STATUS = "无售后单"


@dataclass(frozen=True)
class AfterSaleRecord:
    order_no: str
    kind: str
    amount: float
    status: str
    applied_at: str
    note: str


SEED_AFTER_SALE_ROWS: tuple[tuple[str, str, float, str, str, str], ...] = (
    ("A1007", "refund", 89.0, "退款中", "2026-12-04 09:10", "商品降价，申请退款"),
    ("A1004", "reship", 0.0, "补发审核中", "2026-12-04 15:22", "运输破损，申请补发"),
    ("A1010", "compensation", 50.0, "待审核", "2026-12-07 10:05", "延迟发货，申请赔付"),
)


def seed_after_sale() -> list[AfterSaleRecord]:
    return [AfterSaleRecord(*row) for row in SEED_AFTER_SALE_ROWS]


class InMemoryAfterSaleRepository:
    def __init__(self, records: list[AfterSaleRecord] | None = None) -> None:
        rows = seed_after_sale() if records is None else records
        self._records = {record.order_no.upper(): record for record in rows}

    async def get(self, order_no: str) -> AfterSaleRecord | None:
        return self._records.get(order_no.upper())

    async def apply(self, order_no: str, status: str, kind: str = "refund") -> AfterSaleRecord:
        """仅供审批执行器调用：写入售后单状态，不改变金额与申请时间。"""
        key = order_no.upper()
        record = self._records.get(key)
        if record is None:
            record = AfterSaleRecord(
                key, kind, 0.0, status, datetime.now().isoformat(timespec="seconds"), "审批执行"
            )
        else:
            record = replace(record, status=status)
        self._records[key] = record
        return record

    async def remove(self, order_no: str) -> None:
        """回滚时撤销审批执行前不存在的售后单。"""
        self._records.pop(order_no.upper(), None)
