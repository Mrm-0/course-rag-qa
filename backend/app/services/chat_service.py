import asyncio
import time
from dataclasses import dataclass
from typing import Any, AsyncIterator

from fastapi import HTTPException, status
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_owned_course
from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import AsyncSessionLocal
from app.models import Conversation, Message, User
from app.schemas.chat import ChatRequest
from app.services.rag.chain import stream_answer
from app.services.rag.prompt import format_sources
from app.services.rag.retriever import retrieve
from app.utils.text import truncate_text
from app.utils.time import utcnow

logger = get_logger(__name__)


@dataclass
class PreparedChat:
    """一次问答在开始流式输出之前的全部准备结果。"""

    conversation_id: int
    course_id: int
    question: str
    chat_history: list[BaseMessage]
    hits: list[dict[str, Any]]
    sources: list[dict[str, Any]]


async def _save_assistant_message(conversation_id: int, content: str, sources: list[dict]) -> int:
    async with AsyncSessionLocal() as session:
        message = Message(
            conversation_id=conversation_id,
            role="assistant",
            content=content,
            sources=sources,
        )
        session.add(message)
        conversation = await session.get(Conversation, conversation_id)
        if conversation is not None:
            conversation.updated_at = utcnow()
        await session.commit()
        await session.refresh(message)
        return message.id


async def _resolve_conversation(
    db: AsyncSession, current_user: User, payload: ChatRequest
) -> Conversation | None:
    """校验已有会话归属；未传 conversation_id 时返回 None（暂不创建会话）。"""
    if payload.conversation_id is None:
        return None

    conversation = await db.get(Conversation, payload.conversation_id)
    if conversation is None or conversation.course_id != payload.course_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")
    if conversation.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该会话")
    return conversation


async def _load_chat_history(db: AsyncSession, conversation_id: int) -> list[BaseMessage]:
    rows = (
        await db.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.id.desc())
            .limit(settings.HISTORY_WINDOW)
        )
    ).scalars().all()
    return [
        HumanMessage(content=row.content) if row.role == "user" else AIMessage(content=row.content)
        for row in reversed(rows)
    ]


async def prepare_chat(db: AsyncSession, current_user: User, payload: ChatRequest) -> PreparedChat:
    """校验课程/会话归属、准备历史上下文并完成知识库检索，检索成功后才保存用户问题。"""
    await get_owned_course(payload.course_id, db, current_user)
    conversation = await _resolve_conversation(db, current_user, payload)
    chat_history = (
        await _load_chat_history(db, conversation.id) if conversation is not None else []
    )

    # 先执行检索：失败时返回 502，不产生孤立的会话与用户消息
    try:
        hits = await asyncio.to_thread(retrieve, payload.question, payload.course_id)
    except Exception as exc:
        logger.exception(
            "知识库检索失败 course_id=%s conversation_id=%s",
            payload.course_id,
            payload.conversation_id,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=f"知识库检索失败：{exc}"
        ) from exc

    if conversation is None:
        conversation = Conversation(
            course_id=payload.course_id,
            user_id=current_user.id,
            title=truncate_text(payload.question, 30),
        )
        db.add(conversation)
        await db.flush()

    conversation.updated_at = utcnow()
    db.add(Message(conversation_id=conversation.id, role="user", content=payload.question))
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise
    conversation_id = conversation.id

    sources = format_sources(hits)
    logger.info(
        "问答准备完成 conversation_id=%s course_id=%s hits=%s",
        conversation_id,
        payload.course_id,
        len(hits),
    )
    return PreparedChat(
        conversation_id=conversation_id,
        course_id=payload.course_id,
        question=payload.question,
        chat_history=chat_history,
        hits=hits,
        sources=sources,
    )


async def stream_chat_events(prepared: PreparedChat) -> AsyncIterator[tuple[str, Any]]:
    """执行流式生成并持久化回答，按协议依次产出 (事件名, 数据) 。"""
    conversation_id = prepared.conversation_id
    yield ("meta", {"conversation_id": conversation_id})
    yield ("sources", prepared.sources)

    started = time.perf_counter()
    chunks: list[str] = []
    try:
        async for token in stream_answer(prepared.question, prepared.hits, prepared.chat_history):
            chunks.append(token)
            yield ("delta", {"content": token})
    except Exception as exc:
        logger.exception("生成回答失败 conversation_id=%s", conversation_id)
        answer = "".join(chunks)
        if answer:
            try:
                await _save_assistant_message(conversation_id, answer, prepared.sources)
            except Exception:
                logger.exception("保存部分回答失败 conversation_id=%s", conversation_id)
        yield ("error", {"message": f"生成回答失败：{exc}", "partial": bool(answer)})
        return

    answer = "".join(chunks)
    try:
        message_id = await _save_assistant_message(conversation_id, answer, prepared.sources)
    except Exception as exc:
        logger.exception("保存回答失败 conversation_id=%s", conversation_id)
        yield ("error", {"message": f"保存回答失败：{exc}", "partial": False})
        return

    logger.info(
        "问答完成 conversation_id=%s message_id=%s chars=%s elapsed=%.1fs",
        conversation_id,
        message_id,
        len(answer),
        time.perf_counter() - started,
    )
    yield ("done", {"conversation_id": conversation_id, "message_id": message_id})
