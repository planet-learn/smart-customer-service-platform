"""订单仓储：本机兜底为内存实现，生产可替换 PostgreSQL。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class OrderRecord:
    order_no: str
    product: str
    amount: float
    status: str
    created_at: str
    phone: str


SEED_ORDER_ROWS: tuple[tuple[str, str, float, str, str, str], ...] = (
    ("A1001", "无线蓝牙耳机", 299.0, "待发货", "2026-12-01 10:24", "13900000001"),
    ("A1002", "机械键盘 87 键", 459.0, "已发货", "2026-12-02 09:12", "13900000002"),
    ("A1003", "便携充电宝 20000mAh", 159.0, "已签收", "2026-11-28 20:05", "13900000003"),
    ("A1004", "降噪头戴耳机", 899.0, "运输中", "2026-12-03 14:31", "13900000004"),
    ("A1005", "手机支架", 39.0, "已完成", "2026-11-20 11:47", "13900000005"),
    ("A1006", "USB-C 数据线 2m", 29.0, "已完成", "2026-11-18 16:22", "13900000006"),
    ("A1007", "智能手表表带", 89.0, "退款中", "2026-12-04 08:15", "13900000007"),
    ("A1008", "无线鼠标", 129.0, "待发货", "2026-12-05 19:03", "13900000008"),
    ("A1009", "拓展坞 六合一", 229.0, "已发货", "2026-12-06 13:40", "13900000009"),
    ("A1010", "笔记本内胆包", 79.0, "已签收", "2026-11-25 17:28", "13900000010"),
)


def seed_orders() -> list[OrderRecord]:
    return [OrderRecord(*row) for row in SEED_ORDER_ROWS]


class InMemoryOrderRepository:
    def __init__(self, orders: list[OrderRecord] | None = None) -> None:
        rows = seed_orders() if orders is None else orders
        self._orders = {order.order_no.upper(): order for order in rows}

    async def get(self, order_no: str, phone: str | None = None) -> OrderRecord | None:
        record = self._orders.get(order_no.upper())
        if record is None:
            return None
        if phone and record.phone != phone:
            return None
        return record
