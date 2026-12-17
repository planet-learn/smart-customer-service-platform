"""HITL：资金动作挂起 → 批准执行 / 驳回回滚 / 用户取消，全程留痕。"""

from support import chat, event_names, event_payload, make_client


def submit_action(client, message: str, session_id: str = "s-hitl") -> dict:
    events = chat(client, message, session_id=session_id)
    return event_payload(events, "approval")


def audit_pairs(detail: dict) -> list[tuple[str, str]]:
    return [(entry["from_status"], entry["to_status"]) for entry in detail["audit"]]


def after_sale_card(events) -> dict:
    return next(payload for name, payload in events if name == "card" and payload["type"] == "after_sale")


def test_fund_action_suspends_with_pending_approval():
    client = make_client()
    approval = submit_action(client, "我要退款 A1002")

    assert approval["status"] == "pending"
    assert approval["kind"] == "refund"
    assert approval["order_no"] == "A1002"
    assert approval["amount"] == 459.0
    pending = client.get("/api/approvals", params={"status": "pending"}).json()["items"]
    assert [item["id"] for item in pending] == [approval["id"]]
    detail = client.get(f"/api/approvals/{approval['id']}").json()
    assert audit_pairs(detail) == [("", "pending")]
    assert detail["intent"] == "after_sale"
    assert detail["slots"]["order_no"] == "A1002"
    assert detail["reason"]


def test_small_amount_refund_still_requires_approval():
    approval = submit_action(make_client(), "我要退款 A1006")

    assert approval["status"] == "pending"
    assert approval["amount"] == 29.0


def test_query_request_does_not_suspend():
    events = chat(make_client(), "A1007 退款进度")

    assert "approval" not in event_names(events)
    assert after_sale_card(events)["status"] == "退款中"


def test_approve_resumes_graph_and_marks_executed():
    client = make_client()
    approval = submit_action(client, "我要退款 A1002")

    response = client.post(f"/api/approvals/{approval['id']}/approve", json={"operator": "cs-alice"})

    assert response.status_code == 200
    assert response.json()["status"] == "executed"
    detail = client.get(f"/api/approvals/{approval['id']}").json()
    assert audit_pairs(detail) == [("", "pending"), ("pending", "approved"), ("approved", "executed")]
    assert [entry["operator"] for entry in detail["audit"]][1] == "cs-alice"
    follow_up = chat(client, "A1002 退款进度", session_id="s-hitl-query")
    assert after_sale_card(follow_up)["status"] == "退款已执行（模拟）"


def test_reject_rolls_back_business_status():
    client = make_client()
    approval = submit_action(client, "我要补发 A1004")

    body = client.post(f"/api/approvals/{approval['id']}/reject", json={"operator": "cs-bob"}).json()

    assert body["status"] == "rolled_back"
    assert ("pending", "rejected") in audit_pairs(body)
    assert ("rejected", "rolled_back") in audit_pairs(body)
    follow_up = chat(client, "A1004 补发进度", session_id="s-hitl-rollback")
    assert after_sale_card(follow_up)["status"] == "补发审核中"


def test_cancel_marks_cancelled_without_execution():
    client = make_client()
    approval = submit_action(client, "我要赔付 A1010")

    body = client.post(f"/api/approvals/{approval['id']}/cancel", json={"operator": "customer"}).json()

    assert body["status"] == "cancelled"
    assert ("pending", "cancelled") in audit_pairs(body)
    assert client.get("/api/approvals", params={"status": "pending"}).json()["items"] == []
    follow_up = chat(client, "A1010 赔付进度", session_id="s-hitl-cancel")
    assert after_sale_card(follow_up)["status"] == "待审核"
