"""物流仓储：本机兜底为内存实现，生产可替换真实物流接口。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class LogisticsRecord:
    order_no: str
    current_status: str
    nodes: tuple[tuple[str, str], ...]


SEED_LOGISTICS_ROWS: tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...] = (
    ("A1002", "运输中", (
        ("2026-12-02 18:20", "商家已发货，顺丰速运 SF1234567890"),
        ("2026-12-03 09:05", "快件已到达杭州转运中心"),
        ("2026-12-03 21:40", "快件已从杭州转运中心发出"),
    )),
    ("A1003", "已签收", (
        ("2026-11-28 21:10", "商家已发货，中通快递 ZT9876543210"),
        ("2026-11-29 14:32", "快件已到达上海分拨中心"),
        ("2026-11-30 08:15", "快件正在派送中"),
        ("2026-11-30 11:02", "快件已签收，签收人：本人"),
    )),
    ("A1004", "运输中", (
        ("2026-11-29 19:22", "商家已发货，京东物流 JD5551234567"),
        ("2026-11-30 07:48", "快件已到达北京亦庄分拣中心"),
        ("2026-12-01 16:05", "快件已从北京亦庄分拣中心发出"),
    )),
    ("A1007", "已签收", (
        ("2026-12-04 09:30", "商家已发货，圆通速递 YT3344556677"),
        ("2026-12-05 10:12", "快件已签收，签收人：前台"),
    )),
    ("A1009", "运输中", (
        ("2026-12-06 14:00", "商家已发货，韵达快递 YD7788990011"),
        ("2026-12-07 08:26", "快件已到达广州转运中心"),
    )),
    ("A1010", "已签收", (
        ("2026-11-25 18:10", "商家已发货，顺丰速运 SF5566778899"),
        ("2026-11-26 12:44", "快件已签收，签收人：门卫"),
    )),
)


def seed_logistics() -> list[LogisticsRecord]:
    return [LogisticsRecord(order_no, status, nodes) for order_no, status, nodes in SEED_LOGISTICS_ROWS]


class InMemoryLogisticsRepository:
    def __init__(self, records: list[LogisticsRecord] | None = None) -> None:
        rows = seed_logistics() if records is None else records
        self._records = {record.order_no.upper(): record for record in rows}

    async def track(self, order_no: str) -> LogisticsRecord | None:
        return self._records.get(order_no.upper())
