from functools import lru_cache
from typing import Any

from langchain_core.embeddings import Embeddings

from app.core.config import settings

EMBEDDING_BATCH_SIZE = 16


class APIEmbeddings(Embeddings):
    """OpenAI 兼容协议 Embedding 接口封装（默认硅基流动 BAAI/bge-m3）。"""

    def __init__(
        self,
        model_name: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> None:
        self.model_name = model_name or settings.EMBEDDING_MODEL
        self.api_key = api_key or settings.EMBEDDING_API_KEY
        self.base_url = (base_url or settings.EMBEDDING_BASE_URL).rstrip("/")
        self._client: Any = None

    @property
    def client(self) -> Any:
        if self._client is None:
            if not self.api_key:
                raise ValueError("缺少 EMBEDDING_API_KEY，请在 backend/.env 中配置")
            from openai import OpenAI

            self._client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=60.0,
                max_retries=2,
            )
        return self._client

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors: list[list[float]] = []
        for start in range(0, len(texts), EMBEDDING_BATCH_SIZE):
            batch = texts[start : start + EMBEDDING_BATCH_SIZE]
            response = self.client.embeddings.create(model=self.model_name, input=batch)
            items = sorted(response.data, key=lambda item: item.index)
            vectors.extend(item.embedding for item in items)
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


@lru_cache
def get_embeddings() -> Embeddings:
    return APIEmbeddings()
