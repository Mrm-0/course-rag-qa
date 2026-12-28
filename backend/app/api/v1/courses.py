import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models import Conversation, Course, Document, Message
from app.schemas.course import CourseCreate, CourseOut, CourseUpdate
from app.services.rag.vectorstore import get_vector_store

router = APIRouter(prefix="/courses", tags=["课程管理"])


async def _get_course_or_404(course_id: int, db: AsyncSession) -> Course:
    course = await db.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="课程不存在")
    return course


@router.get("", response_model=list[CourseOut])
async def list_courses(db: AsyncSession = Depends(get_db)) -> list[Course]:
    result = await db.execute(select(Course).order_by(Course.id.desc()))
    return list(result.scalars().all())


@router.post("", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
async def create_course(payload: CourseCreate, db: AsyncSession = Depends(get_db)) -> Course:
    course = Course(name=payload.name.strip(), description=payload.description)
    db.add(course)
    await db.commit()
    await db.refresh(course)
    return course


@router.get("/{course_id}", response_model=CourseOut)
async def get_course(course_id: int, db: AsyncSession = Depends(get_db)) -> Course:
    return await _get_course_or_404(course_id, db)


@router.put("/{course_id}", response_model=CourseOut)
async def update_course(
    course_id: int, payload: CourseUpdate, db: AsyncSession = Depends(get_db)
) -> Course:
    course = await _get_course_or_404(course_id, db)
    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] is not None:
        updates["name"] = updates["name"].strip()
    for field, value in updates.items():
        if value is not None:
            setattr(course, field, value)
    await db.commit()
    await db.refresh(course)
    return course


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course(course_id: int, db: AsyncSession = Depends(get_db)) -> Response:
    course = await _get_course_or_404(course_id, db)

    documents = list(
        (await db.execute(select(Document).where(Document.course_id == course_id))).scalars().all()
    )
    if documents:
        store = get_vector_store()
        for document in documents:
            await asyncio.to_thread(store.delete_by_doc, document.id)
            try:
                Path(document.file_path).unlink(missing_ok=True)
            except OSError:
                pass

    conversation_ids = select(Conversation.id).where(Conversation.course_id == course_id)
    await db.execute(delete(Message).where(Message.conversation_id.in_(conversation_ids)))
    await db.execute(delete(Conversation).where(Conversation.course_id == course_id))
    await db.execute(delete(Document).where(Document.course_id == course_id))
    await db.delete(course)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
