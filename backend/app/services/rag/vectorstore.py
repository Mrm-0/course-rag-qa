from functools import lru_cache
from pathlib import Path
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings
from langchain_core.documents import Document

from app.core.config import settings
from app.services.rag.embeddings import get_embeddings

COLLECTION_NAME = "course_chunks"


class ChromaVectorStore:
    """Chroma 持久化向量库封装：新增 / 相似度检索 / 按文档删除。"""

    def __init__(self, persist_dir: Path | None = None, collection_name: str = COLLECTION_NAME) -> None:
        self.persist_dir = Path(persist_dir or settings.CHROMA_DIR)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(self.persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def add_documents(self, document_id: int, course_id: int, chunks: list[Document]) -> int:
        if not chunks:
            return 0
        texts = [chunk.page_content for chunk in chunks]
        embeddings = get_embeddings().embed_documents(texts)
        ids: list[str] = []
        metadatas: list[dict[str, Any]] = []
        for index, chunk in enumerate(chunks):
            ids.append(f"doc-{document_id}-chunk-{index}")
            metadata = {
                key: value
                for key, value in chunk.metadata.items()
                if isinstance(value, (str, int, float, bool))
            }
            metadata["document_id"] = document_id
            metadata["course_id"] = course_id
            metadata.setdefault("chunk_index", index)
            metadatas.append(metadata)
        self._collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
        )
        return len(chunks)

    def query_candidates(
        self,
        query_embedding: list[float],
        course_id: int,
        top_k: int,
    ) -> list[dict[str, Any]]:
        """按向量相似度取候选片段（含向量），供 MMR 等上层检索算法使用。"""
        if top_k <= 0 or self.count() == 0:
            return []
        result = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where={"course_id": course_id},
            include=["documents", "metadatas", "distances", "embeddings"],
        )
        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        ids = (result.get("ids") or [[]])[0]
        raw_embeddings = result.get("embeddings")
        embeddings = raw_embeddings[0] if raw_embeddings is not None and len(raw_embeddings) else []
        hits: list[dict[str, Any]] = []
        for index, (content, metadata, distance) in enumerate(zip(documents, metadatas, distances)):
            embedding = embeddings[index] if index < len(embeddings) else []
            hits.append(
                {
                    "id": ids[index] if index < len(ids) else f"row-{index}",
                    "content": content,
                    "metadata": metadata or {},
                    "score": round(1.0 - float(distance), 4),
                    "embedding": [float(value) for value in embedding],
                }
            )
        return hits

    def get_course_documents(self, course_id: int) -> list[dict[str, Any]]:
        """读取指定课程在 Chroma 中的全部切片（id/内容/元数据），供 BM25 等关键词检索使用。"""
        if self.count() == 0:
            return []
        result = self._collection.get(
            where={"course_id": course_id},
            include=["documents", "metadatas"],
        )
        ids = result.get("ids") or []
        documents = result.get("documents") or []
        metadatas = result.get("metadatas") or []
        return [
            {"id": chunk_id, "content": content, "metadata": metadata or {}}
            for chunk_id, content, metadata in zip(ids, documents, metadatas)
        ]

    def search(self, query: str, course_id: int, top_k: int | None = None) -> list[dict[str, Any]]:
        k = top_k or settings.TOP_K
        query_embedding = get_embeddings().embed_query(query)
        hits = self.query_candidates(query_embedding, course_id, k)
        return [
            {"content": hit["content"], "metadata": hit["metadata"], "score": hit["score"]}
            for hit in hits
        ]

    def delete_by_doc(self, document_id: int) -> None:
        self._collection.delete(where={"document_id": document_id})

    def count(self) -> int:
        return self._collection.count()


@lru_cache
def get_vector_store() -> ChromaVectorStore:
    return ChromaVectorStore()
