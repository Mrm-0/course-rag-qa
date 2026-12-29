from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _strip_non_empty_name(value: object) -> object:
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip()
    return value


class CourseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = ""

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        return _strip_non_empty_name(value)


class CourseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        return _strip_non_empty_name(value)


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    user_id: int | None = None
    created_at: datetime
