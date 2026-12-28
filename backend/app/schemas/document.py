from datetime import datetime

from pydantic import BaseModel, ConfigDict, computed_field


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    filename: str
    stored_name: str
    file_path: str
    file_type: str
    file_size: int
    status: str
    chunk_count: int
    error_message: str | None = None
    created_at: datetime

    @computed_field
    @property
    def file_url(self) -> str:
        """原文静态访问地址（对应 /uploads 静态挂载）。"""
        return f"/uploads/{self.stored_name}"
