import asyncio

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_owned_course
from app.core.logging import get_logger
from app.db.session import get_db
from app.models import Conversation, Course, Document, Message, User
from app.schemas.course import CourseCreate, CourseOut, CourseUpdate
from app.services.rag.vectorstore import get_vector_store
from app.utils.files import remove_file_quietly

logger = get_logger(__name__)
router = APIRouter(prefix="/courses", tags=["课程管理"])


@router.get("", response_model=list[CourseOut])
async def list_courses(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Course]:
    result = await db.execute(
        select(Course)
        .where(Course.user_id == current_user.id)
        .order_by(Course.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())


@router.post("", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
async def create_course(
    payload: CourseCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Course:
    course = Course(name=payload.name, description=payload.description, user_id=current_user.id)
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
    await get_owned_course(course_id, db, current_user)

    documents = list(
        (await db.execute(select(Document).where(Document.course_id == course_id))).scalars().all()
    )
    document_targets = [(document.id, document.file_path) for document in documents]

    conversation_ids = select(Conversation.id).where(Conversation.course_id == course_id)
    try:
        await db.execute(
            delete(Message)
            .where(Message.conversation_id.in_(conversation_ids))
            .execution_options(synchronize_session=False)
        )
        await db.execute(
            delete(Conversation)
            .where(Conversation.course_id == course_id)
            .execution_options(synchronize_session=False)
        )
        await db.execute(
            delete(Document)
            .where(Document.course_id == course_id)
            .execution_options(synchronize_session=False)
        )
        await db.execute(delete(Course).where(Course.id == course_id))
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    # 数据库删除提交成功后再清理向量与物理文件，避免事务回滚后外部资源已被清理
    store = get_vector_store()
    for document_id, file_path in document_targets:
        try:
            await asyncio.to_thread(store.delete_by_doc, document_id)
        except Exception:
            logger.exception("删除课程向量失败 course_id=%s document_id=%s", course_id, document_id)
        remove_file_quietly(file_path)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
