"""会话查询接口：返回会话历史、摘要、当前意图与待审批单。"""

from support import chat, make_client


def test_session_endpoint_returns_history_and_state():
    client = make_client()
    chat(client, "帮我查一下订单 A1001", session_id="sess-api")

    body = client.get("/api/sessions/sess-api").json()

    assert body["session_id"] == "sess-api"
    assert body["intent"] == "order"
    assert body["slots"]["order_no"] == "A1001"
    assert [item["role"] for item in body["messages"]] == ["user", "assistant"]
    assert body["messages"][0]["content"] == "帮我查一下订单 A1001"
    assert body["pending_approval"] is None


def test_session_endpoint_exposes_pending_approval():
    client = make_client()
    chat(client, "我要退款 A1002", session_id="sess-approval")

    body = client.get("/api/sessions/sess-approval").json()

    assert body["pending_approval"]["status"] == "pending"
    assert body["pending_approval"]["order_no"] == "A1002"


def test_unknown_session_returns_empty_shell():
    body = make_client().get("/api/sessions/not-exist").json()

    assert body["session_id"] == "not-exist"
    assert body["messages"] == []
