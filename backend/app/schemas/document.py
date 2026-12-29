from datetime import datetime

from pydantic import BaseModel, ConfigDict, computed_field


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    filename: str
    stored_name: str
    file_type: str
    file_size: int
    status: str
    chunk_count: int
    error_message: str | None = None
    created_at: datetime

    @computed_field
    @property
    def file_url(self) -> str:
        """受鉴权保护的原文访问地址（需携带 Bearer 令牌请求）。"""
        return f"/api/v1/documents/{self.id}/file"
