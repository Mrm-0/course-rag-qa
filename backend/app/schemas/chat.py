from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    course_id: int
    question: str = Field(min_length=1, max_length=2000)
    conversation_id: int | None = None


class SourceOut(BaseModel):
    index: int | None = None
    document_id: int | None = None
    filename: str | None = None
    page: int | None = None
    content: str
    score: float | None = None
