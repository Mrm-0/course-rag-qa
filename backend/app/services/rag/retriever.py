import math
from typing import Any

from app.core.config import settings
from app.services.rag.embeddings import get_embeddings
from app.services.rag.vectorstore import get_vector_store


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def mmr_select(
    query_embedding: list[float],
    candidates: list[dict[str, Any]],
    top_k: int,
    lambda_mult: float = 0.6,
) -> list[dict[str, Any]]:
    """在候选片段上执行 MMR：兼顾与问题的相关性（lambda_mult）和结果多样性（1 - lambda_mult）。"""
    if not candidates or top_k <= 0:
        return []
    top_k = min(top_k, len(candidates))
    remaining = list(candidates)
    selected: list[dict[str, Any]] = []

    while remaining and len(selected) < top_k:
        if not selected:
            best = max(remaining, key=lambda item: item["score"])
        else:
            def mmr_score(item: dict[str, Any]) -> float:
                embedding = item.get("embedding") or []
                relevance = _cosine_similarity(query_embedding, embedding)
                redundancy = max(
                    _cosine_similarity(embedding, chosen.get("embedding") or [])
                    for chosen in selected
                )
                return lambda_mult * relevance - (1 - lambda_mult) * redundancy

            best = max(remaining, key=mmr_score)
        remaining.remove(best)
        selected.append(best)

    return selected


def retrieve(
    query: str,
    course_id: int,
    top_k: int | None = None,
    fetch_k: int | None = None,
    lambda_mult: float | None = None,
) -> list[dict[str, Any]]:
    """在指定课程的知识库中做 MMR 检索，返回 [{content, metadata, score}]。"""
    k = top_k if top_k is not None else settings.TOP_K
    fetch = fetch_k if fetch_k is not None else max(settings.MMR_FETCH_K, k)
    alpha = lambda_mult if lambda_mult is not None else settings.MMR_LAMBDA

    query_embedding = get_embeddings().embed_query(query)
    store = get_vector_store()
    candidates = store.query_candidates(query_embedding, course_id, fetch)
    selected = mmr_select(query_embedding, candidates, k, alpha)
    return [
        {
            "content": item["content"],
            "metadata": item["metadata"],
            "score": item["score"],
        }
        for item in selected
    ]
