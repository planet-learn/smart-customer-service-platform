"""售后工具：政策条款来自知识库，售后单只读查询。"""

from typing import Any

from app.knowledge import SIMILARITY_THRESHOLD
from app.tools.registry import ToolRegistry

TOPIC_QUERIES = {"refund": "退款到账政策", "reship": "补发规则", "compensation": "赔付标准"}
TOPIC_DOCS = {"refund": "KB-REFUND", "reship": "KB-RESHIP", "compensation": "KB-COMPENSATION"}
TOPIC_LABELS = {"refund": "退款", "reship": "补发", "compensation": "赔付"}

GET_POLICY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "topic": {"type": "string", "description": "售后主题：refund / reship / compensation"},
    },
    "required": ["topic"],
}

QUERY_AFTER_SALE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "order_no": {"type": "string", "description": "订单号，例如 A1007"},
    },
    "required": ["order_no"],
}


def register_after_sale_tools(registry: ToolRegistry, after_sale: Any, knowledge: Any) -> None:
    @registry.register("get_after_sale_policy", "按主题检索售后政策条款，条款来自知识库", GET_POLICY_SCHEMA)
    async def get_after_sale_policy(topic: str):
        chunks = await knowledge.search(TOPIC_QUERIES.get(topic, topic), top_k=3)
        clauses = [
            {
                "doc_id": chunk.doc_id,
                "title": chunk.title,
                "chunk_id": chunk.chunk_id,
                "clause": chunk.text,
                "score": chunk.score,
            }
            for chunk in chunks
            if chunk.score >= SIMILARITY_THRESHOLD
            and (topic not in TOPIC_DOCS or chunk.doc_id == TOPIC_DOCS[topic])
        ]
        return {
            "topic": topic,
            "label": TOPIC_LABELS.get(topic, "售后"),
            "clauses": clauses,
            "found": bool(clauses),
        }

    @registry.register("query_after_sale", "按订单号查询售后单，只读", QUERY_AFTER_SALE_SCHEMA)
    async def query_after_sale(order_no: str):
        return await after_sale.get(order_no)
