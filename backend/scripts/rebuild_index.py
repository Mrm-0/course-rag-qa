"""离线重建文档索引。

用法（在 backend 目录下执行）：
    python scripts/rebuild_index.py [--course-id ID] [--document-id ID] [--failed-only]

不传筛选条件时重建全部文档；脚本直接读取 data/uploads/ 中保存的原始文件，
重新执行 解析 → 切分 → 向量化 → 覆盖写入 Chroma 的流程，并同步更新 documents 表状态。
"""

import argparse
import asyncio
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select

from app.core.logging import get_logger, setup_logging
from app.db.init_db import init_db
from app.db.session import AsyncSessionLocal, engine
from app.models import Document
from app.services.document_service import ingest_document

logger = get_logger("scripts.rebuild_index")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="离线重建课程文档的向量索引")
    parser.add_argument("--course-id", type=int, default=None, help="只重建指定课程下的文档")
    parser.add_argument("--document-id", type=int, default=None, help="只重建指定 ID 的单个文档")
    parser.add_argument("--failed-only", action="store_true", help="只重建当前状态为 failed 的文档")
    return parser.parse_args()


async def run(args: argparse.Namespace) -> int:
    await init_db()
    started = time.perf_counter()
    stats = {"total": 0, "success": 0, "failed": 0}

    try:
        async with AsyncSessionLocal() as session:
            stmt = select(Document).order_by(Document.id)
            if args.course_id is not None:
                stmt = stmt.where(Document.course_id == args.course_id)
            if args.document_id is not None:
                stmt = stmt.where(Document.id == args.document_id)
            if args.failed_only:
                stmt = stmt.where(Document.status == "failed")

            documents = list((await session.execute(stmt)).scalars().all())
            if not documents:
                logger.warning("没有符合条件的文档需要重建索引")
                return 0

            logger.info("待重建索引文档数：%s", len(documents))
            for document in documents:
                stats["total"] += 1
                file_path = Path(document.file_path)
                if not file_path.is_file():
                    document.status = "failed"
                    document.chunk_count = 0
                    document.error_message = "重建索引失败：原始文件不存在"
                    await session.commit()
                    stats["failed"] += 1
                    logger.warning(
                        "文件缺失，无法重建 id=%s filename=%s path=%s",
                        document.id,
                        document.filename,
                        file_path,
                    )
                    continue

                document.status = "processing"
                document.error_message = None
                await session.commit()

                try:
                    chunk_count = await asyncio.to_thread(
                        ingest_document,
                        file_path,
                        document.filename,
                        document.id,
                        document.course_id,
                    )
                    document.status = "ready"
                    document.chunk_count = chunk_count
                    document.error_message = None
                    stats["success"] += 1
                    logger.info(
                        "重建成功 id=%s filename=%s chunks=%s",
                        document.id,
                        document.filename,
                        chunk_count,
                    )
                except Exception as exc:
                    document.status = "failed"
                    document.chunk_count = 0
                    document.error_message = f"重建索引失败：{exc}"
                    stats["failed"] += 1
                    logger.exception("重建失败 id=%s filename=%s", document.id, document.filename)

                await session.commit()
    finally:
        await engine.dispose()

    elapsed = time.perf_counter() - started
    logger.info(
        "重建完成：总计 %s 个，成功 %s 个，失败 %s 个，耗时 %.1fs",
        stats["total"],
        stats["success"],
        stats["failed"],
        elapsed,
    )
    return 1 if stats["failed"] else 0


def main() -> int:
    setup_logging()
    args = parse_args()
    return asyncio.run(run(args))


if __name__ == "__main__":
    sys.exit(main())
