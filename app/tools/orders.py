"""订单查询工具：MCP 风格注册，参数 Schema 显式声明。"""

from typing import Any

from app.tools.errors import ToolError
from app.tools.registry import NOT_FOUND, ToolRegistry

QUERY_ORDER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "order_no": {"type": "string", "description": "订单号，例如 A1001"},
        "phone": {"type": "string", "description": "下单手机号，用于身份校验"},
    },
    "required": ["order_no"],
}


def register_order_tools(registry: ToolRegistry, orders: Any) -> None:
    @registry.register("query_order", "按订单号查询订单详情，可选手机号校验", QUERY_ORDER_SCHEMA)
    async def query_order(order_no: str, phone: str | None = None):
        record = await orders.get(order_no, phone)
        if record is None:
            raise ToolError(NOT_FOUND, f"查无订单：{order_no}")
        return record
