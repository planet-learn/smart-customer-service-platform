"""售后仓储：本机兜底为内存实现，只读查询，不含任何资金动作。"""

from dataclasses import dataclass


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
