import json

import pytest
from fastapi.testclient import TestClient

from app.deps import Deps
from app.llm.stub import StubLLM
from app.main import create_app


class CountingStubLLM(StubLLM):
    def __init__(self) -> None:
        self.calls = 0

    async def complete(self, prompt: str, system: str | None = None) -> str:
        self.calls += 1
        return await super().complete(prompt, system)


class ScriptedLLM(StubLLM):
    """按顺序返回预设输出，用来验证路由修复重试与解析失败降级。"""

    def __init__(self, outputs: list[str]) -> None:
        self.outputs = list(outputs)
        self.calls = 0

    async def complete(self, prompt: str, system: str | None = None) -> str:
        self.calls += 1
        return self.outputs.pop(0) if self.outputs else "无法解析"


def make_client(llm: StubLLM | None = None) -> TestClient:
    return TestClient(create_app(deps=Deps(llm=llm or StubLLM())))


def chat(client: TestClient, message: str, session_id: str = "s-1") -> list[tuple[str, dict]]:
    response = client.post("/api/chat", json={"session_id": session_id, "message": message})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    return parse_sse(response.text)


def parse_sse(raw: str) -> list[tuple[str, dict]]:
    events = []
    for block in raw.strip().split("\n\n"):
        lines = [line for line in block.splitlines() if line]
        name = next(line[len("event: "):] for line in lines if line.startswith("event: "))
        payload = next(line[len("data: "):] for line in lines if line.startswith("data: "))
        events.append((name, json.loads(payload)))
    return events


def done_payload(events: list[tuple[str, dict]]) -> dict:
    names = [name for name, _ in events]
    assert names[-1] == "done"
    assert "token" in names
    return events[-1][1]


def event_payload(events: list[tuple[str, dict]], name: str) -> dict:
    matched = [payload for event, payload in events if event == name]
    assert matched, f"未收到 {name} 事件，实际事件：{[e for e, _ in events]}"
    return matched[0]


def test_greeting_replies_without_calling_router():
    llm = CountingStubLLM()
    events = chat(make_client(llm), "你好")

    payload = done_payload(events)
    assert payload["intent"] is None
    assert payload["fast_path"] == "greeting"
    assert llm.calls == 0


def test_explicit_human_request_skips_router_and_raises_handoff():
    llm = CountingStubLLM()
    events = chat(make_client(llm), "帮我转人工")

    payload = done_payload(events)
    assert payload["intent"] == "human_transfer"
    assert event_payload(events, "handoff")["reason"] == "user_request"
    assert llm.calls == 0


def test_high_risk_words_raise_handoff_without_router_call():
    llm = CountingStubLLM()
    events = chat(make_client(llm), "再不解决我就去投诉曝光")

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
    assert "订单号" in "".join(p["text"] for e, p in events if e == "token")


def test_router_output_repair_retries_once_then_succeeds():
    valid = json.dumps({
        "intent": "knowledge", "urgency": "normal", "resolved_query": "退款多久到账",
        "missing_slots": [], "high_risk": False, "reason": "政策问题",
    }, ensure_ascii=False)
    llm = ScriptedLLM(["这不是 JSON", valid])
    events = chat(make_client(llm), "退款多久到账")

    payload = done_payload(events)
    assert payload["intent"] == "knowledge"
    assert llm.calls == 2


def test_router_output_unparsable_after_repair_falls_back_to_clarify():
    llm = ScriptedLLM(["不是 JSON", "还是不是 JSON"])
    events = chat(make_client(llm), "退款多久到账")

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


def test_route_decision_is_logged(caplog):
    with caplog.at_level("INFO", logger="app"):
        chat(make_client(), "帮我查一下订单 A1001")

    assert any("route_decision" in record.getMessage() for record in caplog.records)
