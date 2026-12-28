import asyncio
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_owned_course
from app.core.config import settings
from app.db.session import get_db
from app.models import Document, User
from app.schemas.document import DocumentOut
from app.services.document_service import ingest_document
from app.services.rag.loader import SUPPORTED_EXTENSIONS
from app.services.rag.vectorstore import get_vector_store

router = APIRouter(prefix="/documents", tags=["文档管理"])

MAX_UPLOAD_SIZE = 50 * 1024 * 1024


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
    original_name = Path(file.filename or "").name
    ext = Path(original_name).suffix.lower()
    if not original_name or ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"仅支持 {', '.join(sorted(SUPPORTED_EXTENSIONS))} 格式的文件",
        )

    await get_owned_course(course_id, db, current_user)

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
        status="processing",
    )
    db.add(document)
    await db.commit()
    await db.refresh(document)

    try:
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
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Document]:
    await get_owned_course(course_id, db, current_user)
    result = await db.execute(
        select(Document).where(Document.course_id == course_id).order_by(Document.id.desc())
    )
    return list(result.scalars().all())


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    document = await _get_owned_document(document_id, current_user, db)
    store = get_vector_store()
    await asyncio.to_thread(store.delete_by_doc, document.id)
    try:
        Path(document.file_path).unlink(missing_ok=True)
    except OSError:
        pass
    await db.delete(document)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{document_id}/reindex", response_model=DocumentOut)
async def reindex_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Document:
    document = await _get_owned_document(document_id, current_user, db)
    file_path = Path(document.file_path)
    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="原始文件不存在，无法重建索引"
        )

    document.status = "processing"
    document.error_message = None
    await db.commit()

    try:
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
