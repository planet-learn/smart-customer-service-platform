"""可观测性：路由、工具、拒答、审批与流式计数都可通过 /metrics 复盘。"""

from support import chat, make_client


def test_metrics_report_route_tool_and_stream_counts():
    client = make_client()
    chat(client, "帮我查一下订单 A1001")

    snapshot = client.get("/metrics").json()
    assert snapshot["counters"]["route_decisions:order"] == 1
    assert snapshot["tools"]["query_order"]["calls"] == 1
    assert snapshot["tools"]["query_order"]["errors"] == 0
    assert snapshot["counters"]["stream_chunks"] > 0
    assert snapshot["counters"].get("knowledge_rejections", 0) == 0
    assert snapshot["llm"]["calls"] >= 1
    assert snapshot["llm"]["total_ms"] >= 0


def test_metrics_count_tool_errors():
    client = make_client()
    chat(client, "我的快递到哪了 A9999")

    snapshot = client.get("/metrics").json()
    assert snapshot["tools"]["query_order"]["errors"] >= 1


def test_metrics_count_knowledge_rejection_and_approval_created():
    client = make_client()
    chat(client, "会员等级有什么规则", session_id="m-1")
    chat(client, "我要退款 A1002", session_id="m-2")

    snapshot = client.get("/metrics").json()
    assert snapshot["counters"]["knowledge_rejections"] == 1
    assert snapshot["counters"]["approvals_created"] == 1
