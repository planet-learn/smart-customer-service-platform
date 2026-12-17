"""知识问答：命中给引用、未命中拒答、检索实现可替换。"""

from app.repositories.knowledge import InMemoryKnowledgeRepository
from support import chat, done_payload, event_names, make_client, reply_text


def citation_payloads(events) -> list[dict]:
    return [payload for name, payload in events if name == "citation"]


def test_policy_question_is_answered_with_citation():
    events = chat(make_client(), "退款多久到账")

    assert done_payload(events)["intent"] == "knowledge"
    citations = citation_payloads(events)
    assert citations, f"命中知识库必须返回引用，实际事件：{event_names(events)}"
    assert len(citations) <= 3
    citation = citations[0]
    assert citation["doc_id"]
    assert citation["title"]
    assert citation["snippet"]
    assert citation["score"] > 0
    assert citation["title"] in reply_text(events)


def test_transport_refund_question_cites_refund_policy():
    events = chat(make_client(), "运输中能不能退")

    titles = [payload["title"] for payload in citation_payloads(events)]
    assert "退款政策" in titles


def test_question_outside_knowledge_base_is_rejected_without_citation():
    events = chat(make_client(), "会员等级有什么规则")

    assert done_payload(events)["intent"] == "knowledge"
    assert citation_payloads(events) == []
    reply = reply_text(events)
    assert "暂时无法确认" in reply
    assert "转人工" in reply


def test_knowledge_repository_is_swappable_through_deps():
    empty = InMemoryKnowledgeRepository(docs=[])
    events = chat(make_client(knowledge=empty), "退款多久到账")

    assert citation_payloads(events) == []
    assert "暂时无法确认" in reply_text(events)
