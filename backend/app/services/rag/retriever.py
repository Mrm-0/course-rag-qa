import logging
import math
import re
from typing import Any

import jieba
from rank_bm25 import BM25Okapi

from app.core.config import settings
from app.core.logging import get_logger
from app.services.rag.embeddings import get_embeddings
from app.services.rag.reranker import rerank_hits
from app.services.rag.vectorstore import get_vector_store

jieba.setLogLevel(logging.WARNING)
logger = get_logger(__name__)

_TOKEN_PATTERN = re.compile(r"[\w\u4e00-\u9fff]")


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


def tokenize_for_bm25(text: str) -> list[str]:
    """对中英文混排文本做 jieba 分词并过滤标点/空白，供 BM25 使用。"""
    tokens: list[str] = []
    for token in jieba.cut(text.lower()):
        token = token.strip()
        if token and _TOKEN_PATTERN.search(token):
            tokens.append(token)
    return tokens


def _build_bm25(corpus: list[list[str]]) -> BM25Okapi:
    """构建 BM25 并修正小语料下的 IDF。

    rank_bm25 的 Okapi 实现中，df > N/2 的词 IDF 为负，会被截断为 epsilon * average_idf；
    当知识库很小（甚至只有 1 篇文档）时 average_idf <= 0，所有词权重为 0，BM25 会完全失效。
    这里改用恒正的 BM25L 风格 IDF：log(1 + (N - df + 0.5) / (df + 0.5))。
    """
    bm25 = BM25Okapi(corpus)
    total = len(corpus)
    doc_freq: dict[str, int] = {}
    for doc in corpus:
        for token in set(doc):
            doc_freq[token] = doc_freq.get(token, 0) + 1
    for token in bm25.idf:
        df = doc_freq.get(token, 0)
        bm25.idf[token] = math.log(1.0 + (total - df + 0.5) / (df + 0.5))
    return bm25


def bm25_recall(query: str, course_id: int, top_k: int) -> list[dict[str, Any]]:
    """关键词召回通道：读取指定课程在 Chroma 中的全部切片，用 BM25 计算关键词相关性。"""
    if top_k <= 0:
        return []
    chunks = get_vector_store().get_course_documents(course_id)
    if not chunks:
        return []
    corpus = [tokenize_for_bm25(chunk["content"] or "") for chunk in chunks]
    if not any(corpus):
        return []
    query_tokens = tokenize_for_bm25(query)
    if not query_tokens:
        return []

    scores = _build_bm25(corpus).get_scores(query_tokens)
    ranked = sorted(
        (
            {
                "id": chunk["id"],
                "content": chunk["content"],
                "metadata": chunk["metadata"],
                "score": round(float(score), 4),
            }
            for chunk, score in zip(chunks, scores)
        ),
        key=lambda item: item["score"],
        reverse=True,
    )
    return [item for item in ranked[:top_k] if item["score"] > 0]


def fuse_rankings(
    route_results: dict[str, list[dict[str, Any]]],
    rrf_k: int = 60,
) -> list[dict[str, Any]]:
    """用 RRF（倒数排名融合）合并多路召回结果，同一 chunk 在多路中出现时分数累加。"""
    fused: dict[str, dict[str, Any]] = {}
    for route, hits in route_results.items():
        for rank, hit in enumerate(hits, start=1):
            chunk_id = hit["id"]
            entry = fused.setdefault(
                chunk_id,
                {
                    "id": chunk_id,
                    "content": hit["content"],
                    "metadata": hit["metadata"],
                    "rrf_score": 0.0,
                    "route_scores": {},
                    "routes": [],
                },
            )
            entry["rrf_score"] += 1.0 / (rrf_k + rank)
            entry["route_scores"][route] = hit.get("score")
            if route not in entry["routes"]:
                entry["routes"].append(route)
    for entry in fused.values():
        entry["rrf_score"] = round(entry["rrf_score"], 6)
    return sorted(fused.values(), key=lambda item: item["rrf_score"], reverse=True)


def retrieve(
    query: str,
    course_id: int,
    top_k: int | None = None,
) -> list[dict[str, Any]]:
    """多路召回 + 融合 + 重排检索。

    1. 语义通道：bge-m3 向量检索候选 + MMR 去冗余；
    2. 关键词通道：BM25（jieba 分词）召回；
    3. RRF 融合两路结果；
    4. bge-reranker-v2-m3 重排（失败自动降级为 RRF 排序），返回 top_k 个片段。
    """
    k = top_k if top_k is not None else settings.TOP_K
    store = get_vector_store()

    query_embedding = get_embeddings().embed_query(query)
    dense_candidates = store.query_candidates(
        query_embedding, course_id, max(settings.MMR_FETCH_K, settings.DENSE_RECALL_K)
    )
    dense_hits = mmr_select(query_embedding, dense_candidates, settings.DENSE_RECALL_K, settings.MMR_LAMBDA)
    bm25_hits = bm25_recall(query, course_id, settings.BM25_RECALL_K)

    fused = fuse_rankings({"dense": dense_hits, "bm25": bm25_hits}, settings.RRF_K)
    if not fused:
        logger.info("检索无命中 course_id=%s", course_id)
        return []

    candidates = fused[: max(settings.RERANK_CANDIDATES, k)]
    reranked = rerank_hits(query, candidates, k)
    logger.info(
        "检索完成 course_id=%s dense=%s bm25=%s fused=%s rerank_enabled=%s",
        course_id,
        len(dense_hits),
        len(bm25_hits),
        len(candidates),
        settings.RERANK_ENABLED,
    )
    return [
        {
            "content": item["content"],
            "metadata": item["metadata"],
            "score": item["score"],
            "rrf_score": item.get("rrf_score"),
            "route_scores": item.get("route_scores", {}),
            "routes": item.get("routes", []),
        }
        for item in reranked
    ]
