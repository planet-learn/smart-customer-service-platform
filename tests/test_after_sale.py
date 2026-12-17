"""售后域：只读结论卡片、政策依据引用，不执行资金动作。"""

import asyncio

from app.repositories.after_sale import InMemoryAfterSaleRepository, seed_after_sale
from support import chat, done_payload, event_names, make_client, reply_text


def after_sale_card(events) -> dict:
    cards = [payload for name, payload in events if name == "card" and payload["type"] == "after_sale"]
    assert cards, f"未返回售后结论卡片，实际事件：{event_names(events)}"
    return cards[0]


def test_existing_after_sale_order_returns_conclusion_card():
    events = chat(make_client(), "A1007 退款进度")

    card = after_sale_card(events)
    assert card["order_no"] == "A1007"
    assert card["kind"] == "退款"
    assert card["status"] == "退款中"
    assert card["conclusion"]
    assert card["policy_basis"]["title"] == "退款政策"
    assert card["policy_basis"]["clause"]
    assert card["next_step"]
    assert done_payload(events)["intent"] == "after_sale"


def test_policy_basis_is_emitted_as_citation_event():
    events = chat(make_client(), "A1010 赔付进度")

    citations = [payload for name, payload in events if name == "citation"]
    assert citations
    assert citations[0]["doc_id"] == "KB-COMPENSATION"
    assert citations[0]["title"] == "赔付标准"
    assert citations[0]["snippet"]


def test_order_without_after_sale_record_does_not_claim_execution():
    events = chat(make_client(), "A1001 退款进度")

    card = after_sale_card(events)
    assert card["status"] == "无售后单"
    reply = reply_text(events)
    assert "不会自动执行" in reply or "未执行" in reply
    assert "已退款" not in reply


def test_after_sale_query_does_not_mutate_records():
    repository = InMemoryAfterSaleRepository(seed_after_sale())
    before = asyncio.run(repository.get("A1007"))

    chat(make_client(after_sale=repository), "A1007 退款进度")

    assert asyncio.run(repository.get("A1007")) == before


def test_missing_policy_basis_asks_for_human_handoff():
    events = chat(make_client(), "A1001 我要售后")

    assert not [payload for name, payload in events if name == "card"]
    assert "转人工" in reply_text(events)
