"""物流查询工具。"""

from typing import Any

from app.tools.errors import ToolError
from app.tools.registry import NOT_FOUND, ToolRegistry

TRACK_LOGISTICS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "order_no": {"type": "string", "description": "订单号，例如 A1002"},
    },
    "required": ["order_no"],
}


def register_logistics_tools(registry: ToolRegistry, logistics: Any) -> None:
    @registry.register("track_logistics", "按订单号查询物流轨迹与当前状态", TRACK_LOGISTICS_SCHEMA)
    async def track_logistics(order_no: str):
        record = await logistics.track(order_no)
        if record is None:
            raise ToolError(NOT_FOUND, f"查无物流：{order_no}")
        return record
