import asyncio

import pytest

from app.repositories.orders import InMemoryOrderRepository, seed_orders
from app.tools.errors import ToolError
from app.tools.registry import ToolRegistry
from support import chat, done_payload, event_names, make_client, reply_text


class BrokenOrderRepository:
    async def get(self, order_no: str, phone: str | None = None):
        raise RuntimeError("仓储不可用")


class CorruptedOrderRepository:
    """返回字段缺失的记录，用来验证卡片校验失败后的降级。"""

    async def get(self, order_no: str, phone: str | None = None):
        from app.repositories.orders import OrderRecord

        return OrderRecord(order_no=order_no, product="", amount=-1.0, status="", created_at="", phone="")


def test_order_query_returns_structured_card():
    events = chat(make_client(), "帮我查一下订单 A1001")

    card = [payload for name, payload in events if name == "card"][0]
    assert card["type"] == "order"
    assert card["order_no"] == "A1001"
    assert {"product", "amount", "status", "created_at"} <= set(card)
    assert card["product"] in reply_text(events)


def test_unknown_order_returns_explicit_not_found_reply_without_card():
    events = chat(make_client(), "帮我查一下订单 A9999")

    assert "card" not in event_names(events)
    assert "没有查到" in reply_text(events)
    assert done_payload(events)["errors"] == []


def test_repository_failure_falls_back_to_system_error_reply():
    events = chat(make_client(orders=BrokenOrderRepository()), "帮我查一下订单 A1001")

    assert "card" not in event_names(events)
    assert "系统繁忙" in reply_text(events)
    assert any("tool_system_error" in item for item in done_payload(events)["errors"])


def test_invalid_card_degrades_to_plain_text_and_records_error():
    events = chat(make_client(orders=CorruptedOrderRepository()), "帮我查一下订单 A1001")

    payload = done_payload(events)
    assert "card" not in event_names(events)
    assert "A1001" in reply_text(events)
    assert any("order_card_invalid" in item for item in payload["errors"])


def test_phone_slot_filters_mismatched_order():
    events = chat(make_client(), "帮我查一下订单 A1001 手机号 13900000002")

    assert "没有查到" in reply_text(events)


def test_tool_registry_rejects_missing_required_argument():
    registry = ToolRegistry()

    @registry.register("ping", "测试工具", {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]})
    async def ping(name: str) -> str:
        return name

    with pytest.raises(ToolError) as excinfo:
        asyncio.run(registry.call("ping"))

    assert excinfo.value.kind == "invalid_args"


def test_seed_orders_expose_ten_queryable_records():
    orders = seed_orders()
    repository = InMemoryOrderRepository(orders)

    assert len(orders) == 10
    assert asyncio.run(repository.get("A1001")) is not None
