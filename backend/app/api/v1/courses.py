import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_owned_course
from app.db.session import get_db
from app.models import Conversation, Course, Document, Message, User
from app.schemas.course import CourseCreate, CourseOut, CourseUpdate
from app.services.rag.vectorstore import get_vector_store

router = APIRouter(prefix="/courses", tags=["课程管理"])


@router.get("", response_model=list[CourseOut])
async def list_courses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Course]:
    result = await db.execute(
        select(Course).where(Course.user_id == current_user.id).order_by(Course.id.desc())
    )
    return list(result.scalars().all())


@router.post("", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
async def create_course(
    payload: CourseCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Course:
    course = Course(name=payload.name.strip(), description=payload.description, user_id=current_user.id)
    db.add(course)
    await db.commit()
    await db.refresh(course)
    return course


@router.get("/{course_id}", response_model=CourseOut)
async def get_course(
    course_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Course:
    return await get_owned_course(course_id, db, current_user)


@router.put("/{course_id}", response_model=CourseOut)
async def update_course(
    course_id: int,
    payload: CourseUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Course:
    course = await get_owned_course(course_id, db, current_user)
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
async def delete_course(
    course_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    course = await get_owned_course(course_id, db, current_user)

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
