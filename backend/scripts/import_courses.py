"""离线批量导入课程资料。

用法（在 backend 目录下执行）：
    python scripts/import_courses.py <资料根目录> [--username admin] [--password 密码]
                                     [--recursive] [--force]

目录约定：<资料根目录>/<课程名>/<资料文件>，每个一级子目录对应一门课程。
脚本直接复用 services 中的解析 → 切分 → 向量化 → Chroma 入库流程，不经过 HTTP 接口。
"""

import argparse
import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger, setup_logging
from app.core.security import hash_password
from app.db.init_db import init_db
from app.db.session import AsyncSessionLocal, engine
from app.models import Course, Document, User
from app.services.document_service import ingest_document
from app.utils.files import (
    compute_content_hash,
    get_file_extension,
    is_supported_file,
    remove_file_quietly,
    save_upload_file,
)

logger = get_logger("scripts.import_courses")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="离线批量导入课程资料（每个一级子目录为一门课程）")
    parser.add_argument("source_dir", help="资料根目录，内部每个一级子目录为一门课程")
    parser.add_argument(
        "--username",
        default="admin",
        help="导入资料的归属用户名，默认 admin；用户不存在时需同时提供 --password 才自动创建",
    )
    parser.add_argument("--password", default=None, help="用户名不存在时用于自动创建该用户的密码（至少 6 位）")
    parser.add_argument("--recursive", action="store_true", help="递归扫描课程子目录内的资料文件")
    parser.add_argument("--force", action="store_true", help="同名已就绪文档也强制用新文件覆盖并重新入库")
    return parser.parse_args()


async def _get_or_create_user(session: AsyncSession, username: str, password: str | None) -> User:
    user = (
        await session.execute(select(User).where(User.username == username))
    ).scalar_one_or_none()
    if user is not None:
        return user
    if not password:
        raise ValueError(f"用户 {username} 不存在，请先注册该用户或通过 --password 提供密码以自动创建")
    if len(password) < 6:
        raise ValueError("--password 至少需要 6 个字符")
    user = User(username=username, hashed_password=hash_password(password))
    session.add(user)
    await session.commit()
    await session.refresh(user)
    logger.info("已自动创建用户 %s（id=%s）", user.username, user.id)
    return user


async def _get_or_create_course(session: AsyncSession, name: str, user: User) -> tuple[Course, bool]:
    course = (
        await session.execute(
            select(Course).where(Course.name == name, Course.user_id == user.id)
        )
    ).scalars().first()
    if course is not None:
        return course, False
    course = Course(name=name, description="由离线脚本导入的课程资料", user_id=user.id)
    session.add(course)
    await session.commit()
    await session.refresh(course)
    return course, True


def _collect_course_files(course_dir: Path, recursive: bool) -> list[Path]:
    iterator = course_dir.rglob("*") if recursive else course_dir.iterdir()
    return sorted(
        path
        for path in iterator
        if path.is_file() and not path.name.startswith(".") and is_supported_file(path.name)
    )


async def _import_file(session: AsyncSession, course: Course, source_path: Path, force: bool) -> str:
    original_name = source_path.name
    ext = get_file_extension(original_name)
    try:
        content = await asyncio.to_thread(source_path.read_bytes)
    except OSError as exc:
        logger.error("读取文件失败 %s：%s", source_path, exc)
        return "failed"

    existing = (
        await session.execute(
            select(Document)
            .where(Document.course_id == course.id, Document.filename == original_name)
            .order_by(Document.id.desc())
        )
    ).scalars().first()

    if existing is not None and existing.status == "ready" and not force:
        logger.info("[skip] %s/%s 已存在且已入库", course.name, original_name)
        return "skipped"

    stored_name, file_path = await asyncio.to_thread(
        save_upload_file, settings.UPLOAD_DIR, ext, content
    )
    content_hash = compute_content_hash(content)

    if existing is not None:
        await asyncio.to_thread(remove_file_quietly, existing.file_path)
        existing.stored_name = stored_name
        existing.file_path = str(file_path)
        existing.file_type = ext.lstrip(".")
        existing.file_size = len(content)
        existing.content_hash = content_hash
        existing.status = "processing"
        existing.error_message = None
        document = existing
        outcome = "updated"
    else:
        document = Document(
            course_id=course.id,
            filename=original_name,
            stored_name=stored_name,
            file_path=str(file_path),
            file_type=ext.lstrip("."),
            file_size=len(content),
            content_hash=content_hash,
            status="processing",
        )
        session.add(document)
        outcome = "created"

    await session.commit()
    await session.refresh(document)

    try:
        chunk_count = await asyncio.to_thread(
            ingest_document, file_path, original_name, document.id, course.id
        )
        document.status = "ready"
        document.chunk_count = chunk_count
        document.error_message = None
    except Exception as exc:
        document.status = "failed"
        document.chunk_count = 0
        document.error_message = f"文档入库失败：{exc}"
        logger.exception("文档入库失败 %s/%s", course.name, original_name)

    await session.commit()

    if document.status == "ready":
        logger.info("[%s] %s/%s -> ready, chunks=%s", outcome, course.name, original_name, document.chunk_count)
        return outcome
    return "failed"


async def run(args: argparse.Namespace) -> int:
    source_dir = Path(args.source_dir)
    if not source_dir.is_dir():
        logger.error("资料根目录不存在或不是目录：%s", source_dir)
        return 1

    await init_db()
    stats = {
        "courses_created": 0,
        "courses_reused": 0,
        "created": 0,
        "updated": 0,
        "skipped": 0,
        "failed": 0,
    }

    try:
        async with AsyncSessionLocal() as session:
            try:
                user = await _get_or_create_user(session, args.username, args.password)
            except ValueError as exc:
                logger.error("%s", exc)
                return 1

            course_dirs = sorted(
                path for path in source_dir.iterdir() if path.is_dir() and not path.name.startswith(".")
            )
            if not course_dirs:
                logger.warning("资料根目录 %s 下没有课程子目录（应形如 <根目录>/<课程名>/<资料文件>）", source_dir)
                return 1

            for course_dir in course_dirs:
                files = await asyncio.to_thread(_collect_course_files, course_dir, args.recursive)
                if not files:
                    logger.warning("课程目录 %s 中没有支持的资料文件，已跳过", course_dir.name)
                    continue

                course, created = await _get_or_create_course(session, course_dir.name, user)
                stats["courses_created" if created else "courses_reused"] += 1
                logger.info(
                    "课程「%s」（id=%s，%s）共发现 %s 个文件",
                    course.name,
                    course.id,
                    "新建" if created else "复用",
                    len(files),
                )
                for file_path in files:
                    outcome = await _import_file(session, course, file_path, args.force)
                    stats[outcome] += 1
    finally:
        await engine.dispose()

    logger.info(
        "导入完成：课程新建 %s 门 / 复用 %s 门；文档新增 %s 个 / 覆盖更新 %s 个 / 跳过 %s 个 / 失败 %s 个",
        stats["courses_created"],
        stats["courses_reused"],
        stats["created"],
        stats["updated"],
        stats["skipped"],
        stats["failed"],
    )
    return 1 if stats["failed"] else 0


def main() -> int:
    setup_logging()
    args = parse_args()
    return asyncio.run(run(args))


if __name__ == "__main__":
    sys.exit(main())
