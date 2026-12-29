import asyncio
from pathlib import Path

from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import AsyncSessionLocal
from app.models import Document
from app.services.rag.loader import load_document
from app.services.rag.splitter import split_documents
from app.services.rag.vectorstore import get_vector_store

logger = get_logger(__name__)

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


async def process_document(document_id: int, failure_prefix: str = "文档入库失败：") -> None:
    """后台任务：在独立会话中完成文档解析、向量化并回写状态（不向调用方抛异常）。"""
    async with AsyncSessionLocal() as db:
        document = await db.get(Document, document_id)
        if document is None:
            return
        file_path = document.file_path
        filename = document.filename
        course_id = document.course_id

    chunk_count = 0
    status_value = "failed"
    error_message: str | None = None
    try:
        async with get_ingest_semaphore():
            chunk_count = await asyncio.to_thread(
                ingest_document, file_path, filename, document_id, course_id
            )
        status_value = "ready"
    except Exception as exc:
        logger.exception("%s document_id=%s", failure_prefix, document_id)
        error_message = f"{failure_prefix}{exc}"

    try:
        async with AsyncSessionLocal() as db:
            document = await db.get(Document, document_id)
            if document is None:
                # 处理期间文档已被删除：清理可能已经写入的向量
                if status_value == "ready":
                    try:
                        await asyncio.to_thread(get_vector_store().delete_by_doc, document_id)
                    except Exception:
                        logger.exception("清理已删除文档的向量失败 document_id=%s", document_id)
                return
            document.status = status_value
            document.chunk_count = chunk_count
            document.error_message = error_message
            await db.commit()
    except Exception:
        logger.exception("回写文档处理结果失败 document_id=%s", document_id)
