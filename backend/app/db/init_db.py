from app import models  # noqa: F401  确保所有模型已注册到 Base.metadata
from app.core.config import settings
from app.db.base import Base
from app.db.session import engine


async def init_db() -> None:
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    settings.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if conn.dialect.name == "sqlite":
            # 轻量兼容旧库：create_all 不会给已存在的表补列/索引
            result = await conn.exec_driver_sql("PRAGMA table_info(documents)")
            columns = {row[1] for row in result.fetchall()}
            if "content_hash" not in columns:
                await conn.exec_driver_sql(
                    "ALTER TABLE documents ADD COLUMN content_hash VARCHAR(64)"
                )
            await conn.exec_driver_sql(
                "CREATE INDEX IF NOT EXISTS ix_documents_content_hash ON documents (content_hash)"
            )
