"""知识域 Agent：只依据检索结果作答，命中给引用，未命中拒答。"""

from app.knowledge import SIMILARITY_THRESHOLD
from app.tools.errors import ToolError
from app.tools.registry import INVALID_ARGS, ToolRegistry

DEFAULT_TOP_K = 3

REJECT_REPLY = "这个问题我暂时无法确认，知识库里没有找到可靠依据。可以回复「转人工」，我帮你转接人工客服。"
SYSTEM_ERROR_REPLY = "知识库暂时不可用，请稍后再试，或回复「转人工」由人工客服处理。"


async def answer(registry: ToolRegistry, query: str, threshold: float = SIMILARITY_THRESHOLD) -> dict:
    try:
        result = await registry.call("search_knowledge", query=query, top_k=DEFAULT_TOP_K)
    except ToolError as exc:
        if exc.kind == INVALID_ARGS:
            return {"reply": REJECT_REPLY, "cards": [], "citations": [], "errors": [f"tool_invalid_args:{exc}"]}
        return {"reply": SYSTEM_ERROR_REPLY, "cards": [], "citations": [], "errors": [f"tool_system_error:{exc}"]}

    hits = [chunk for chunk in result["chunks"] if chunk["score"] >= threshold]
    if not hits:
        return {"reply": REJECT_REPLY, "cards": [], "citations": [], "errors": [], "rejected": True}

    citations = [
        {
            "doc_id": hit["doc_id"],
            "title": hit["title"],
            "chunk_id": hit["chunk_id"],
            "snippet": hit["snippet"],
            "score": hit["score"],
        }
        for hit in hits
    ]
    return {"reply": compose_reply(hits[0]), "cards": [], "citations": citations, "errors": [], "rejected": False}


def compose_reply(best: dict) -> str:
    return f"根据《{best['title']}》：{best['snippet']}如需人工跟进，可以回复「转人工」。"
