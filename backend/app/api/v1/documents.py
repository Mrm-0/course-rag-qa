import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_owned_course
from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import get_db
from app.models import Document, User
from app.schemas.document import DocumentOut
from app.services.document_service import get_ingest_semaphore, ingest_document
from app.services.rag.vectorstore import get_vector_store
from app.utils.files import (
    FileValidationError,
    compute_content_hash,
    get_media_type,
    remove_file_quietly,
    save_upload_file,
    validate_upload,
)

logger = get_logger(__name__)
router = APIRouter(prefix="/documents", tags=["文档管理"])


async def _get_owned_document(document_id: int, current_user: User, db: AsyncSession) -> Document:
    document = await db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文档不存在")
    await get_owned_course(document.course_id, db, current_user)
    return document


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    course_id: int = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Document:
    content = await file.read()
    try:
        original_name, ext = validate_upload(file.filename, content)
    except FileValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    await get_owned_course(course_id, db, current_user)

    content_hash = compute_content_hash(content)
    duplicate = (
        await db.execute(
            select(Document)
            .where(Document.course_id == course_id, Document.content_hash == content_hash)
            .order_by(Document.id.desc())
        )
    ).scalars().first()
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"该课程下已存在相同内容的文档：《{duplicate.filename}》",
        )

    stored_name, file_path = save_upload_file(settings.UPLOAD_DIR, ext, content)

    document = Document(
        course_id=course_id,
        filename=original_name,
        stored_name=stored_name,
        file_path=str(file_path),
        file_type=ext.lstrip("."),
        file_size=len(content),
        content_hash=content_hash,
        status="processing",
    )
    db.add(document)
    await db.commit()
    await db.refresh(document)

    try:
        async with get_ingest_semaphore():
            chunk_count = await asyncio.to_thread(
                ingest_document, file_path, original_name, document.id, course_id
            )
        document.status = "ready"
        document.chunk_count = chunk_count
        document.error_message = None
    except Exception as exc:
        document.status = "failed"
        document.error_message = f"文档入库失败：{exc}"

    await db.commit()
    await db.refresh(document)
    return document


@router.get("", response_model=list[DocumentOut])
async def list_documents(
    course_id: int = Query(..., description="所属课程 ID"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Document]:
    await get_owned_course(course_id, db, current_user)
    result = await db.execute(
        select(Document)
        .where(Document.course_id == course_id)
        .order_by(Document.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())


@router.get("/{document_id}", response_model=DocumentOut)
async def get_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Document:
    return await _get_owned_document(document_id, current_user, db)


@router.get("/{document_id}/file", response_class=FileResponse)
async def preview_document_file(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    """受鉴权保护的原文访问：校验文档归属，以原始文件名内联返回文件内容。"""
    document = await _get_owned_document(document_id, current_user, db)
    file_path = Path(document.file_path)
    if not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="原始文件不存在")

    return FileResponse(
        path=file_path,
        media_type=get_media_type(document.filename or document.stored_name),
        filename=document.filename,
        content_disposition_type="inline",
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    document = await _get_owned_document(document_id, current_user, db)
    stored_file_path = document.file_path
    try:
        await db.delete(document)
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    # 数据库删除提交成功后再清理向量与物理文件，避免事务回滚后文件已被误删
    store = get_vector_store()
    try:
        await asyncio.to_thread(store.delete_by_doc, document_id)
    except Exception:
        logger.exception("删除文档向量失败 document_id=%s", document_id)
    remove_file_quietly(stored_file_path)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{document_id}/reindex", response_model=DocumentOut)
async def reindex_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Document:
    document = await _get_owned_document(document_id, current_user, db)
    if document.status == "processing":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="文档正在处理中，请稍后再试"
        )
    file_path = Path(document.file_path)
    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="原始文件不存在，无法重建索引"
        )

    document.status = "processing"
    document.error_message = None
    await db.commit()

    try:
        async with get_ingest_semaphore():
            chunk_count = await asyncio.to_thread(
                ingest_document, file_path, document.filename, document.id, document.course_id
            )
        document.status = "ready"
        document.chunk_count = chunk_count
        document.error_message = None
    except Exception as exc:
        document.status = "failed"
        document.chunk_count = 0
        document.error_message = f"重建索引失败：{exc}"

    await db.commit()
    await db.refresh(document)
    return document
