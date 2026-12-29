import asyncio
from pathlib import Path

from app.core.config import settings
from app.services.rag.loader import load_document
from app.services.rag.splitter import split_documents
from app.services.rag.vectorstore import get_vector_store

_ingest_semaphore: asyncio.Semaphore | None = None


def get_ingest_semaphore() -> asyncio.Semaphore:
    """进程内并发闸门：限制同时执行的文档解析/向量化任务数量。"""
    global _ingest_semaphore
    if _ingest_semaphore is None:
        _ingest_semaphore = asyncio.Semaphore(max(1, settings.INGEST_MAX_CONCURRENCY))
    return _ingest_semaphore


def ingest_document(file_path: str | Path, filename: str, document_id: int, course_id: int) -> int:
    """解析 → 切分 → 向量化 → 写入 Chroma，返回入库的切片数量。"""
    docs = load_document(file_path, filename)
    if not docs:
        raise ValueError("未提取到文本内容（可能是扫描件或空文档）")
    chunks = split_documents(docs)
    if not chunks:
        raise ValueError("切分后没有有效文本片段")
    store = get_vector_store()
    store.delete_by_doc(document_id)
    return store.add_documents(document_id=document_id, course_id=course_id, chunks=chunks)
