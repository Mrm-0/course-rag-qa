from typing import Any

import httpx

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def _fallback_order(hits: list[dict[str, Any]], top_n: int) -> list[dict[str, Any]]:
    """重排不可用时的降级方案：保留 RRF 融合排序，并用融合分数作为 score。"""
    fallback: list[dict[str, Any]] = []
    for hit in hits[:top_n]:
        item = dict(hit)
        item["score"] = round(float(item.get("rrf_score", 0.0)), 4)
        fallback.append(item)
    return fallback


def rerank_hits(query: str, hits: list[dict[str, Any]], top_n: int) -> list[dict[str, Any]]:
    """调用硅基流动（OpenAI 风格）rerank 接口对候选片段重新排序。

    接口未启用、缺少 API Key 或调用失败时，自动回退为 RRF 融合排序，不中断问答。
    """
    if not hits or top_n <= 0:
        return []
    if not settings.RERANK_ENABLED or not settings.RERANK_API_KEY:
        return _fallback_order(hits, top_n)

    url = f"{settings.RERANK_BASE_URL.rstrip('/')}/rerank"
    payload = {
        "model": settings.RERANK_MODEL,
        "query": query,
        "documents": [hit["content"] for hit in hits],
        "top_n": min(top_n, len(hits)),
    }
    headers = {"Authorization": f"Bearer {settings.RERANK_API_KEY}"}

    try:
        response = httpx.post(url, json=payload, headers=headers, timeout=20.0)
        response.raise_for_status()
        results = (response.json() or {}).get("results") or []
        ordered: list[dict[str, Any]] = []
        for item in results:
            index = item.get("index")
            if index is None or not (0 <= index < len(hits)):
                continue
            hit = dict(hits[index])
            hit["score"] = round(float(item.get("relevance_score", 0.0)), 4)
            hit["rerank_score"] = hit["score"]
            ordered.append(hit)
        if not ordered:
            raise ValueError("重排接口返回空结果")
        return ordered[:top_n]
    except Exception as exc:
        logger.warning("重排接口调用失败，回退为 RRF 融合排序：%s", exc)
        return _fallback_order(hits, top_n)
