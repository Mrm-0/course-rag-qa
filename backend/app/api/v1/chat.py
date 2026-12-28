import json
from typing import AsyncIterator

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.chat import ChatRequest
from app.services.chat_service import prepare_chat, stream_chat_events

router = APIRouter(prefix="/chat", tags=["问答"])


def _sse_event(event: str, data: object) -> dict[str, str]:
    return {"event": event, "data": json.dumps(data, ensure_ascii=False)}


@router.post("/stream")
async def chat_stream(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EventSourceResponse:
    prepared = await prepare_chat(db, current_user, payload)

    async def event_generator() -> AsyncIterator[dict[str, str]]:
        async for event, data in stream_chat_events(prepared):
            yield _sse_event(event, data)

    return EventSourceResponse(event_generator())
