from app.repositories.logistics import InMemoryLogisticsRepository, seed_logistics
from support import chat, done_payload, event_names, make_client, reply_text


class CountingLogisticsRepository:
    def __init__(self) -> None:
        self._inner = InMemoryLogisticsRepository(seed_logistics())
        self.calls = 0

    async def track(self, order_no: str):
        self.calls += 1
        return await self._inner.track(order_no)


def logistics_card(events) -> dict:
    cards = [payload for name, payload in events if name == "card"]
    return next(card for card in cards if card["type"] == "logistics")


def test_logistics_query_returns_trace_card_with_status():
    events = chat(make_client(), "我的快递到哪了 A1002")

    card = logistics_card(events)
    assert card["order_no"] == "A1002"
    assert card["current_status"]
    assert card["nodes"], "轨迹节点不能为空"
    assert all({"time", "description"} <= set(node) for node in card["nodes"])
    times = [node["time"] for node in card["nodes"]]
    assert times == sorted(times), "轨迹必须按时间升序"
    assert card["current_status"] in reply_text(events)


def test_order_without_trace_reports_no_logistics_instead_of_guessing():
    events = chat(make_client(), "我的快递到哪了 A1001")

    assert "logistics" not in [card["type"] for name, card in events if name == "card"]
    assert "暂无物流" in reply_text(events)


def test_unknown_order_reports_not_found():
    events = chat(make_client(), "我的快递到哪了 A9999")

    assert "没有查到" in reply_text(events)
    assert done_payload(events)["errors"] == []


def test_repeated_question_on_same_order_reuses_cached_result():
    repository = CountingLogisticsRepository()
    client = make_client(logistics=repository)

    chat(client, "我的快递到哪了 A1002", session_id="s-log")
    second = chat(client, "再确认下 A1002", session_id="s-log")

    assert repository.calls == 1
    assert logistics_card(second)["order_no"] == "A1002"
