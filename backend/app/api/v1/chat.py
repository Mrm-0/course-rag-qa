import asyncio
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.api.deps import get_current_user, get_owned_course
from app.core.config import settings
from app.db.session import AsyncSessionLocal, get_db
from app.models import Conversation, Message, User
from app.schemas.chat import ChatRequest
from app.services.rag.chain import stream_answer
from app.services.rag.prompt import format_sources
from app.services.rag.retriever import retrieve

router = APIRouter(prefix="/chat", tags=["问答"])


def _sse_event(event: str, data: object) -> dict[str, str]:
    return {"event": event, "data": json.dumps(data, ensure_ascii=False)}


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
            conversation.updated_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(message)
        return message.id


@router.post("/stream")
async def chat_stream(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EventSourceResponse:
    await get_owned_course(payload.course_id, db, current_user)

    conversation: Conversation | None = None
    if payload.conversation_id is not None:
        conversation = await db.get(Conversation, payload.conversation_id)
        if conversation is None or conversation.course_id != payload.course_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")
        if conversation.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该会话")
    else:
        conversation = Conversation(
            course_id=payload.course_id,
            user_id=current_user.id,
            title=payload.question[:30],
        )
        db.add(conversation)
        await db.flush()

    history_rows = (
        await db.execute(
            select(Message)
            .where(Message.conversation_id == conversation.id)
            .order_by(Message.id.desc())
            .limit(settings.HISTORY_WINDOW)
        )
    ).scalars().all()
    chat_history: list[BaseMessage] = [
        HumanMessage(content=row.content) if row.role == "user" else AIMessage(content=row.content)
        for row in reversed(history_rows)
    ]

    db.add(Message(conversation_id=conversation.id, role="user", content=payload.question))
    conversation.updated_at = datetime.now(timezone.utc)
    await db.commit()
    conversation_id = conversation.id

    try:
        hits = await asyncio.to_thread(retrieve, payload.question, payload.course_id)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"知识库检索失败：{exc}") from exc

    sources = format_sources(hits)

    async def event_generator():
        yield _sse_event("meta", {"conversation_id": conversation_id})
        yield _sse_event("sources", sources)
        chunks: list[str] = []
        try:
            async for token in stream_answer(payload.question, hits, chat_history):
                chunks.append(token)
                yield _sse_event("delta", {"content": token})
        except Exception as exc:
            answer = "".join(chunks)
            if answer:
                try:
                    await _save_assistant_message(conversation_id, answer, sources)
                except Exception:
                    pass
            yield _sse_event("error", {"message": f"生成回答失败：{exc}", "partial": bool(answer)})
            return

        answer = "".join(chunks)
        try:
            message_id = await _save_assistant_message(conversation_id, answer, sources)
        except Exception as exc:
            yield _sse_event("error", {"message": f"保存回答失败：{exc}", "partial": False})
            return
        yield _sse_event("done", {"conversation_id": conversation_id, "message_id": message_id})

    return EventSourceResponse(event_generator())
