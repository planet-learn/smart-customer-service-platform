"""本地向量化兜底：字符 n-gram 哈希向量，生产可替换为 BGE-M3 + Milvus。"""

import hashlib
import math
from typing import Protocol

DIMENSION = 512
NGram = tuple[int, ...]


class Embedder(Protocol):
    def embed(self, text: str) -> list[float]: ...


class HashingEmbedder:
    """确定性本地嵌入：把字符一元组与二元组哈希到固定维度并做 L2 归一化。"""

    name = "hashing-ngram"
    dimension = DIMENSION

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        for token in tokens(text):
            digest = hashlib.md5(token.encode("utf-8")).hexdigest()[:8]
            vector[int(digest, 16) % self.dimension] += 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


def tokens(text: str, sizes: NGram = (1, 2)) -> list[str]:
    """中文无空格分词兜底：按字符切一元与二元组。"""
    cleaned = "".join(char for char in text.lower() if not char.isspace())
    result: list[str] = []
    for size in sizes:
        result.extend(cleaned[index:index + size] for index in range(len(cleaned) - size + 1))
    return result


def cosine(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right))
