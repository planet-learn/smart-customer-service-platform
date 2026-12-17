import json

import pytest

from support import (
    CountingStubLLM,
    ScriptedLLM,
    chat,
    done_payload,
    event_payload,
    event_names,
    make_client,
    reply_text,
)


def test_greeting_replies_without_calling_router():
    llm = CountingStubLLM()
    events = chat(make_client(llm=llm), "你好")

    payload = done_payload(events)
    assert payload["intent"] is None
    assert payload["fast_path"] == "greeting"
    assert "token" in event_names(events)
    assert llm.calls == 0


def test_explicit_human_request_skips_router_and_raises_handoff():
    llm = CountingStubLLM()
    events = chat(make_client(llm=llm), "帮我转人工")

    payload = done_payload(events)
    assert payload["intent"] == "human_transfer"
    assert event_payload(events, "handoff")["reason"] == "user_request"
    assert llm.calls == 0


def test_high_risk_words_raise_handoff_without_router_call():
    llm = CountingStubLLM()
    events = chat(make_client(llm=llm), "再不解决我就去投诉曝光")

    payload = done_payload(events)
    assert payload["intent"] == "human_transfer"
    assert event_payload(events, "handoff")["reason"] == "high_risk"
    assert llm.calls == 0


@pytest.mark.parametrize(
    ("message", "intent"),
    [
        ("帮我查一下订单 A1001", "order"),
        ("我的快递到哪了 A1001", "logistics"),
        ("退款多久到账", "knowledge"),
        ("我要申请退款", "after_sale"),
        ("找人工客服", "human_transfer"),
    ],
)
def test_router_recognises_each_intent(message, intent):
    events = chat(make_client(), message)

    assert done_payload(events)["intent"] == intent


def test_missing_order_number_triggers_single_slot_clarify():
    events = chat(make_client(), "帮我查一下订单")

    payload = done_payload(events)
    assert payload["intent"] == "order"
    assert payload["missing_slots"] == ["order_no"]
    assert payload["routed_to"] is None
    assert "订单号" in reply_text(events)


def test_router_output_repair_retries_once_then_succeeds():
    valid = json.dumps({
        "intent": "knowledge", "urgency": "normal", "resolved_query": "退款多久到账",
        "missing_slots": [], "high_risk": False, "reason": "政策问题",
    }, ensure_ascii=False)
    llm = ScriptedLLM(["这不是 JSON", valid])
    events = chat(make_client(llm=llm), "退款多久到账")

    payload = done_payload(events)
    assert payload["intent"] == "knowledge"
    assert llm.calls == 2


def test_router_output_unparsable_after_repair_falls_back_to_clarify():
    llm = ScriptedLLM(["不是 JSON", "还是不是 JSON"])
    events = chat(make_client(llm=llm), "退款多久到账")

    payload = done_payload(events)
    assert payload["intent"] == "clarify"
    assert payload["errors"], "解析失败必须记录错误"
    assert llm.calls == 2


def test_clarify_turns_accumulate_and_escalate_to_human():
    client = make_client()
    turns = [done_payload(chat(client, "帮我查订单", session_id="s-9")) for _ in range(4)]

    assert [turn["clarify_turns"] for turn in turns[:3]] == [1, 2, 3]
    assert turns[3]["intent"] == "human_transfer"
    assert turns[3]["handoff_reason"] == "clarify_limit"


def test_slots_persist_across_turns_after_user_supplies_order_number():
    client = make_client()
    first = done_payload(chat(client, "帮我查订单", session_id="s-7"))
    second = done_payload(chat(client, "A1001", session_id="s-7"))

    assert first["missing_slots"] == ["order_no"]
    assert second["missing_slots"] == []
    assert second["slots"]["order_no"] == "A1001"
    assert second["clarify_turns"] == 0


def test_router_high_risk_flag_routes_to_human():
    high_risk = json.dumps({
        "intent": "after_sale", "urgency": "high", "resolved_query": "我要投诉",
        "missing_slots": [], "high_risk": True, "reason": "情绪激烈",
    }, ensure_ascii=False)
    events = chat(make_client(llm=ScriptedLLM([high_risk])), "这个订单我不满意")

    payload = done_payload(events)
    assert payload["intent"] == "human_transfer"
    assert payload["handoff_reason"] == "high_risk"
    assert event_payload(events, "handoff")["reason"] == "high_risk"


def test_strong_emotion_triggers_handoff_without_router_call():
    llm = CountingStubLLM()
    events = chat(make_client(llm=llm), "我非常生气，你们太差了")

    payload = done_payload(events)
    assert payload["intent"] == "human_transfer"
    assert payload["handoff_reason"] == "high_risk"
    assert llm.calls == 0


def test_route_decision_is_logged(caplog):
    with caplog.at_level("INFO", logger="app"):
        chat(make_client(), "帮我查一下订单 A1001")

    assert any("route_decision" in record.getMessage() for record in caplog.records)
