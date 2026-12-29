from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    course_id: int
    question: str = Field(min_length=1, max_length=2000)
    conversation_id: int | None = None

    @field_validator("question", mode="before")
    @classmethod
    def strip_question(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value


class SourceOut(BaseModel):
    index: int | None = None
    document_id: int | None = None
    filename: str | None = None
    page: int | None = None
    content: str
    score: float | None = None
