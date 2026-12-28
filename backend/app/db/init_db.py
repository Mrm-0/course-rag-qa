from app import models  # noqa: F401  确保所有模型已注册到 Base.metadata
from app.core.config import settings
from app.db.base import Base
from app.db.session import engine


async def init_db() -> None:
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    settings.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
