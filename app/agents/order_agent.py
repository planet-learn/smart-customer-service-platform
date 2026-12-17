"""订单域 Agent：只通过工具取数，输出结构化订单卡片。"""

from pydantic import ValidationError

from app.cards import OrderCard
from app.repositories.orders import OrderRecord
from app.tools.errors import ToolError
from app.tools.registry import INVALID_ARGS, NOT_FOUND, ToolRegistry

NOT_FOUND_REPLY = "没有查到该订单号对应的订单，请核对订单号后再试。"
SYSTEM_ERROR_REPLY = "系统繁忙，请稍后再试，或回复「转人工」由人工客服处理。"
INVALID_ARGS_REPLY = "订单信息不完整，请提供正确的订单号。"


async def answer(registry: ToolRegistry, slots: dict[str, str]) -> dict:
    order_no = slots.get("order_no", "")
    arguments = {"order_no": order_no}
    if slots.get("phone"):
        arguments["phone"] = slots["phone"]
    try:
        record = await registry.call("query_order", **arguments)
    except ToolError as exc:
        if exc.kind == NOT_FOUND:
            return {"reply": NOT_FOUND_REPLY, "cards": [], "errors": []}
        if exc.kind == INVALID_ARGS:
            return {"reply": INVALID_ARGS_REPLY, "cards": [], "errors": [f"tool_invalid_args:{exc}"]}
        return {"reply": SYSTEM_ERROR_REPLY, "cards": [], "errors": [f"tool_system_error:{exc}"]}

    card, errors = build_card(record)
    if card is None:
        return {"reply": plain_text(record), "cards": [], "errors": [*errors, "card_fallback_text"]}
    return {"reply": card_text(card), "cards": [card.model_dump()], "errors": errors}


def build_card(record: OrderRecord) -> tuple[OrderCard | None, list[str]]:
    """卡片校验失败纠错重试一次，仍失败交由调用方降级为纯文本。"""
    errors: list[str] = []
    for attempt in (1, 2):
        try:
            return OrderCard.model_validate(record, from_attributes=True), errors
        except ValidationError:
            errors.append(f"order_card_invalid_attempt_{attempt}")
    return None, errors


def card_text(card: OrderCard) -> str:
    return (
        f"订单 {card.order_no}：{card.product}，金额 ¥{card.amount:.2f}，"
        f"当前状态「{card.status}」，下单时间 {card.created_at}。"
    )


def plain_text(record: OrderRecord) -> str:
    return f"订单 {record.order_no} 已查到，但详情暂时无法完整展示，请稍后再试。"
