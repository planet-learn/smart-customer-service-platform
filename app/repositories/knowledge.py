"""知识库仓储：本地切分 + 向量检索兜底，生产可换 Milvus + BGE-M3。"""

from dataclasses import dataclass

from app.knowledge.embedding import Embedder, HashingEmbedder, cosine, tokens


@dataclass(frozen=True)
class KnowledgeDoc:
    doc_id: str
    title: str
    text: str


@dataclass(frozen=True)
class KnowledgeChunk:
    doc_id: str
    title: str
    chunk_id: str
    text: str
    score: float = 0.0


SEED_KNOWLEDGE_DOCS: tuple[KnowledgeDoc, ...] = (
    KnowledgeDoc(
        "KB-REFUND",
        "退款政策",
        "退款政策（2026 版）。"
        "未发货订单申请退款，无需说明理由，审核通过后立即原路退回。"
        "运输中的订单可以申请退款，需要先拒收或在签收后寄回，仓库验收通过后 1-3 个工作日退款到账。"
        "退款到账时间以支付渠道为准：银行卡一般 1-3 个工作日，第三方支付当日或次日到账。"
        "定制类商品不支持七天无理由退款。",
    ),
    KnowledgeDoc(
        "KB-RESHIP",
        "补发规则",
        "补发规则。"
        "商品出现漏发、错发、运输破损，可在签收后 48 小时内申请补发。"
        "补发不收取任何额外费用，同一订单最多补发一次。"
        "补发申请需要人工审核，审核通过后 24 小时内发出，补发物流单号会通过短信通知。",
    ),
    KnowledgeDoc(
        "KB-LOGISTICS",
        "物流时效",
        "物流时效说明。"
        "华东与华南地区下单后 48 小时内发货，偏远地区 72 小时内发货。"
        "普通快递运输时效为 2-4 天，偏远地区为 4-7 天。"
        "大促期间物流时效可能延长 1-3 天，具体以快递轨迹为准。",
    ),
    KnowledgeDoc(
        "KB-COMPENSATION",
        "赔付标准",
        "赔付标准。"
        "延迟发货超过 48 小时，按订单金额的 5% 赔付，单笔最高 50 元。"
        "运输破损或丢件，按商品实际损失赔付，需要提供照片或开箱视频凭证。"
        "赔付属于资金动作，需人工审核，审核通过后 3 个工作日内到账。",
    ),
    KnowledgeDoc(
        "KB-MANUAL",
        "产品手册",
        "产品手册（节选）。"
        "无线蓝牙耳机支持双设备连接，单次充电续航 6 小时，充电盒可额外提供 18 小时电量。"
        "机械键盘 87 键采用热插拔轴座，支持全键无冲，兼容 Windows 与 macOS。"
        "便携充电宝 20000mAh 支持 22.5W 快充，符合民航规定可随身携带登机。",
    ),
)


def seed_knowledge_docs() -> list[KnowledgeDoc]:
    return list(SEED_KNOWLEDGE_DOCS)


def split_document(doc: KnowledgeDoc, max_chars: int = 60) -> list[str]:
    """按句切分后贪心合并，保证单块不超过 max_chars 且尽量语义完整。"""
    sentences = [part for part in doc.text.replace("\n", "").split("。") if part.strip()]
    chunks: list[str] = []
    buffer = ""
    for sentence in sentences:
        candidate = f"{buffer}{sentence}。"
        if buffer and len(candidate) > max_chars:
            chunks.append(buffer)
            buffer = f"{sentence}。"
        else:
            buffer = candidate
    if buffer:
        chunks.append(buffer)
    return chunks


class InMemoryKnowledgeRepository:
    """进程内向量索引：文档切分 → 本地嵌入 → 余弦与词覆盖融合排序。"""

    def __init__(
        self,
        docs: list[KnowledgeDoc] | None = None,
        embedder: Embedder | None = None,
        max_chars: int = 40,
    ) -> None:
        self._embedder = embedder or HashingEmbedder()
        rows = seed_knowledge_docs() if docs is None else docs
        self._chunks: list[KnowledgeChunk] = []
        self._vectors: list[list[float]] = []
        self._tokens: list[set[str]] = []
        for doc in rows:
            for index, text in enumerate(split_document(doc, max_chars), start=1):
                self._chunks.append(KnowledgeChunk(doc.doc_id, doc.title, f"{doc.doc_id}#{index}", text))
                self._vectors.append(self._embedder.embed(text))
                self._tokens.append(set(tokens(text)))

    async def search(self, query: str, top_k: int = 3) -> list[KnowledgeChunk]:
        if not query.strip() or not self._chunks:
            return []
        query_tokens = set(tokens(query))
        query_vector = self._embedder.embed(query)
        scored = [
            KnowledgeChunk(
                chunk.doc_id,
                chunk.title,
                chunk.chunk_id,
                chunk.text,
                score=round(
                    0.5 * cosine(query_vector, vector)
                    + 0.5 * (len(query_tokens & chunk_tokens) / len(query_tokens)),
                    4,
                ),
            )
            for chunk, vector, chunk_tokens in zip(self._chunks, self._vectors, self._tokens)
        ]
        scored.sort(key=lambda item: item.score, reverse=True)
        return scored[:max(1, top_k)]
