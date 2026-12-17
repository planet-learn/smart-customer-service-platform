"""多轮补全与指代消解：省略与代词还原到上文订单，无法还原时追问。"""

from support import chat, done_payload, event_names, make_client, reply_text


def cards(events, card_type: str) -> list[dict]:
    return [payload for name, payload in events if name == "card" and payload["type"] == card_type]


def test_pronoun_follow_up_reuses_previous_logistics_order():
    client = make_client()
    chat(client, "我的快递到哪了 A1002", session_id="s-follow")
    events = chat(client, "它现在怎么样了", session_id="s-follow")

    payload = done_payload(events)
    assert payload["intent"] == "logistics"
    assert payload["slots"]["order_no"] == "A1002"
    assert "A1002" in payload["resolved_query"]
    assert cards(events, "logistics")[0]["order_no"] == "A1002"


def test_elliptical_follow_up_keeps_previous_order_intent():
    client = make_client()
    chat(client, "帮我查一下订单 A1001", session_id="s-ellipsis")
    events = chat(client, "那它呢", session_id="s-ellipsis")

    payload = done_payload(events)
    assert payload["intent"] == "order"
    assert cards(events, "order")[0]["order_no"] == "A1001"


def test_unresolvable_reference_asks_back_instead_of_guessing():
    events = chat(make_client(), "它现在怎么样了")

    payload = done_payload(events)
    assert payload["intent"] == "clarify"
    assert not [payload for name, payload in events if name == "card"]
    assert reply_text(events).strip()
    assert "order" not in event_names(events)


def test_missing_slot_is_asked_once_then_completed_by_short_answer():
    client = make_client()
    first = chat(client, "帮我查一下物流", session_id="s-slot")
    second = chat(client, "A1009", session_id="s-slot")

    assert done_payload(first)["missing_slots"] == ["order_no"]
    assert "订单号" in reply_text(first)
    payload = done_payload(second)
    assert payload["intent"] == "logistics"
    assert payload["missing_slots"] == []
    assert cards(second, "logistics")[0]["order_no"] == "A1009"
