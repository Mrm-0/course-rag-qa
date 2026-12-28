import asyncio
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.models import Course, Document
from app.schemas.document import DocumentOut
from app.services.rag.loader import SUPPORTED_EXTENSIONS, load_document

router = APIRouter(prefix="/documents", tags=["文档管理"])

MAX_UPLOAD_SIZE = 50 * 1024 * 1024


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    course_id: int = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> Document:
    original_name = Path(file.filename or "").name
    ext = Path(original_name).suffix.lower()
    if not original_name or ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"仅支持 {', '.join(sorted(SUPPORTED_EXTENSIONS))} 格式的文件",
        )

    course = await db.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="课程不存在")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文件内容为空")
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="文件大小超过 50MB 限制")

    upload_dir = settings.UPLOAD_DIR
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    file_path = upload_dir / stored_name
    file_path.write_bytes(content)

    document = Document(
        course_id=course_id,
        filename=original_name,
        stored_name=stored_name,
        file_path=str(file_path),
        file_type=ext.lstrip("."),
        file_size=len(content),
        status="pending",
    )

    try:
        docs = await asyncio.to_thread(load_document, file_path, original_name)
        if not docs:
            document.status = "failed"
            document.error_message = "未提取到文本内容（可能是扫描件或空文档）"
    except Exception as exc:
        document.status = "failed"
        document.error_message = f"文档解析失败：{exc}"

    db.add(document)
    await db.commit()
    await db.refresh(document)
    return document
