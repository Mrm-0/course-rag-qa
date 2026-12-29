from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "专业课程学习知识库问答系统"

    # 鉴权 / JWT
    SECRET_KEY: str = "dev-insecure-secret-change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7

    # LLM（OpenAI 兼容协议）
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.deepseek.com"
    LLM_MODEL: str = "deepseek-chat"
    LLM_TEMPERATURE: float = 0.3

    # Embedding
    EMBEDDING_PROVIDER: str = "api"
    EMBEDDING_MODEL: str = "BAAI/bge-m3"
    EMBEDDING_API_KEY: str = ""
    EMBEDDING_BASE_URL: str = "https://api.siliconflow.cn/v1"
    # HuggingFace 模型下载源（默认镜像；海外环境可改为 https://huggingface.co）
    HF_ENDPOINT: str = "https://hf-mirror.com"

    # 存储路径
    CHROMA_DIR: Path = BACKEND_DIR / "data" / "chroma"
    UPLOAD_DIR: Path = BACKEND_DIR / "data" / "uploads"
    DATABASE_URL: str = f"sqlite+aiosqlite:///{(BACKEND_DIR / 'data' / 'app.db').as_posix()}"

    # 日志
    LOG_LEVEL: str = "INFO"
    LOG_DIR: Path = BACKEND_DIR / "logs"

    # 检索与切分参数
    CHUNK_SIZE: int = 500
    CHUNK_OVERLAP: int = 50
    TOP_K: int = 5
    # MMR 检索参数：候选数量与相关性权重（越大越偏相关，越小越偏多样）
    MMR_FETCH_K: int = 20
    MMR_LAMBDA: float = 0.6
    # 多路召回与重排参数
    DENSE_RECALL_K: int = 10
    BM25_RECALL_K: int = 10
    RRF_K: int = 60
    RERANK_CANDIDATES: int = 10
    # 重排模型（OpenAI 兼容服务的 /rerank 接口，未配置 key 或调用失败时自动降级为 RRF 排序）
    RERANK_ENABLED: bool = True
    RERANK_BASE_URL: str = "https://api.siliconflow.cn/v1"
    RERANK_API_KEY: str = ""
    RERANK_MODEL: str = "BAAI/bge-reranker-v2-m3"
    # 多轮对话带入的历史消息条数上限
    HISTORY_WINDOW: int = 10
    # 文档解析/向量化并发上限（避免多个长请求同时打满 Embedding 接口）
    INGEST_MAX_CONCURRENCY: int = 2

    # 跨域来源（前端开发地址）
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @field_validator("CHROMA_DIR", "UPLOAD_DIR", "LOG_DIR", mode="after")
    @classmethod
    def _resolve_relative_dir(cls, value: Path) -> Path:
        if value.is_absolute():
            return value
        return (BACKEND_DIR / value).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

_INSECURE_SECRET_KEYS = {"dev-insecure-secret-change-me", "please-change-me", "change-me", "secret"}
MIN_SECRET_KEY_LENGTH = 32


def validate_security_settings() -> None:
    """启动时强制校验安全配置，避免使用弱密钥或默认占位密钥运行。"""
    secret_key = (settings.SECRET_KEY or "").strip()
    if not secret_key or secret_key in _INSECURE_SECRET_KEYS:
        raise RuntimeError(
            "SECRET_KEY 不能使用默认占位值，请在 backend/.env 中配置随机密钥："
            "python -c \"import secrets; print(secrets.token_hex(32))\""
        )
    if len(secret_key) < MIN_SECRET_KEY_LENGTH:
        raise RuntimeError(
            f"SECRET_KEY 长度不足 {MIN_SECRET_KEY_LENGTH} 个字符，请重新生成随机密钥："
            "python -c \"import secrets; print(secrets.token_hex(32))\""
        )
