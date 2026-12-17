"""知识模块：向量化与检索的可替换实现集中在此。"""

from app.knowledge.embedding import Embedder, HashingEmbedder, cosine, tokens

SIMILARITY_THRESHOLD = 0.25

__all__ = ["Embedder", "HashingEmbedder", "SIMILARITY_THRESHOLD", "cosine", "tokens"]
