"""物流域 Agent：轨迹只来自工具，不来自模型记忆。"""

from pydantic import BaseModel, Field, ValidationError

from app.repositories.logistics import LogisticsRecord
from app.tools.errors import ToolError
from app.tools.registry import INVALID_ARGS, NOT_FOUND, ToolRegistry

NOT_FOUND_REPLY = "没有查到该订单的物流信息，请先确认订单号是否正确。"
NO_TRACE_REPLY = "该订单暂无物流轨迹，可能尚未发货。"
SYSTEM_ERROR_REPLY = "物流系统繁忙，请稍后再试，或回复「转人工」由人工客服处理。"
INVALID_ARGS_REPLY = "请提供订单号，我帮你查物流。"


class LogisticsNode(BaseModel):
    time: str = Field(min_length=1)
    description: str = Field(min_length=1)


class LogisticsCard(BaseModel):
    type: str = "logistics"
    order_no: str = Field(min_length=1)
    current_status: str = Field(min_length=1)
    nodes: list[LogisticsNode] = Field(min_length=1)


async def answer(registry: ToolRegistry, slots: dict[str, str], cache: dict[str, dict]) -> dict:
    order_no = slots.get("order_no", "")
    cache_key = f"logistics:{order_no}"
    if order_no and cache_key in cache:
        return {**cache[cache_key], "cache": cache}

    try:
        record = await registry.call("track_logistics", order_no=order_no)
    except ToolError as exc:
        if exc.kind == NOT_FOUND:
            return {"reply": await _missing_trace_reply(registry, order_no), "cards": [], "errors": [], "cache": cache}
        if exc.kind == INVALID_ARGS:
            return {"reply": INVALID_ARGS_REPLY, "cards": [], "errors": [f"tool_invalid_args:{exc}"], "cache": cache}
        return {"reply": SYSTEM_ERROR_REPLY, "cards": [], "errors": [f"tool_system_error:{exc}"], "cache": cache}

    if not record.nodes:
        return {"reply": NO_TRACE_REPLY, "cards": [], "errors": [], "cache": cache}

    card = build_card(record)
    if card is None:
        return {
            "reply": f"订单 {record.order_no} 当前状态「{record.current_status}」，轨迹详情暂时无法展示。",
            "cards": [],
            "errors": ["logistics_card_invalid"],
            "cache": cache,
        }

    result = {
        "reply": card_text(card),
        "cards": [card.model_dump()],
        "errors": [],
    }
    return {**result, "cache": {**cache, cache_key: result}}


async def _missing_trace_reply(registry: ToolRegistry, order_no: str) -> str:
    """区分「订单不存在」与「订单存在但尚未发货」。"""
    try:
        await registry.call("query_order", order_no=order_no)
    except ToolError:
        return NOT_FOUND_REPLY
    return NO_TRACE_REPLY


def build_card(record: LogisticsRecord) -> LogisticsCard | None:
    payload = {
        "order_no": record.order_no,
        "current_status": record.current_status,
        "nodes": [{"time": time, "description": description} for time, description in record.nodes],
    }
    try:
        return LogisticsCard.model_validate(payload)
    except ValidationError:
        return None


def card_text(card: LogisticsCard) -> str:
    latest = card.nodes[-1]
    return (
        f"订单 {card.order_no} 当前状态「{card.current_status}」，共 {len(card.nodes)} 个物流节点，"
        f"最新一条：{latest.time} {latest.description}"
    )
