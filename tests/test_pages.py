"""前端两个静态页：客服聊天页与人工审批台，只验证 HTTP 契约与页面要素。"""

from support import make_client


def test_chat_page_is_served_at_root():
    response = make_client().get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    html = response.text
    assert "/api/chat" in html
    assert "localStorage" in html
    assert 'id="chat-log"' in html
    assert 'id="composer"' in html
    for card_type in ("order", "logistics", "after_sale"):
        assert card_type in html
    assert "/cancel" in html


def test_human_console_served_and_polls_pending_approvals():
    response = make_client().get("/human")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    html = response.text
    assert "/api/approvals?status=pending" in html
    assert "3000" in html
    assert 'id="approval-table"' in html
    for feature in ("approve", "reject", "audit"):
        assert feature in html


def test_unknown_page_returns_404():
    assert make_client().get("/not-a-page").status_code == 404
