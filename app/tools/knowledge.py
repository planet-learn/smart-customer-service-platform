"""知识检索工具：MCP 风格注册，返回片段、来源标识与最高相似度。"""

from typing import Any

from app.tools.registry import ToolRegistry

SEARCH_KNOWLEDGE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "query": {"type": "string", "description": "用户问题，指代消解后的可检索文本"},
        "top_k": {"type": "integer", "description": "返回片段数量，默认 3"},
    },
    "required": ["query"],
}


def register_knowledge_tools(registry: ToolRegistry, knowledge: Any) -> None:
    @registry.register("search_knowledge", "检索知识库片段，返回片段、来源标识与最高相似度", SEARCH_KNOWLEDGE_SCHEMA)
    async def search_knowledge(query: str, top_k: int = 3):
        chunks = await knowledge.search(query, top_k)
        return {
            "chunks": [
                {
                    "doc_id": chunk.doc_id,
                    "title": chunk.title,
                    "chunk_id": chunk.chunk_id,
                    "snippet": chunk.text,
                    "score": chunk.score,
                }
                for chunk in chunks
            ],
            "top_score": chunks[0].score if chunks else 0.0,
        }
