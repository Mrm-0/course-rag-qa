import os
import shutil
import tempfile
import uuid
from pathlib import Path

# 必须在导入 app 之前覆盖配置，确保测试使用独立数据库与上传目录
_TMP_DIR = Path(tempfile.mkdtemp(prefix="rag_backend_tests_"))
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{(_TMP_DIR / 'test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(_TMP_DIR / "uploads")
os.environ["CHROMA_DIR"] = str(_TMP_DIR / "chroma")
os.environ["LOG_DIR"] = str(_TMP_DIR / "logs")
os.environ["SECRET_KEY"] = "test-secret-key-with-at-least-32-bytes!!"
os.environ["LLM_API_KEY"] = "test-llm-key"
os.environ["EMBEDDING_API_KEY"] = "test-embedding-key"
os.environ["RERANK_ENABLED"] = "false"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.api.v1 import courses as courses_api  # noqa: E402
from app.api.v1 import documents as documents_api  # noqa: E402
from app.main import app  # noqa: E402
from app.services import document_service  # noqa: E402
from app.services.rag import vectorstore as vectorstore_module  # noqa: E402


class FakeVectorStore:
    """内存版向量库替身，避免测试依赖真实 Chroma 与 Embedding 服务。"""

    def __init__(self) -> None:
        self.chunks: list[dict] = []

    def add_documents(self, document_id: int, course_id: int, chunks: list) -> int:
        self.delete_by_doc(document_id)
        for index, chunk in enumerate(chunks):
            self.chunks.append(
                {
                    "id": f"doc-{document_id}-chunk-{index}",
                    "content": chunk.page_content,
                    "metadata": {**chunk.metadata, "document_id": document_id, "course_id": course_id},
                }
            )
        return len(chunks)

    def delete_by_doc(self, document_id: int) -> None:
        self.chunks = [c for c in self.chunks if c["metadata"].get("document_id") != document_id]

    def get_course_documents(self, course_id: int) -> list[dict]:
        return [c for c in self.chunks if c["metadata"].get("course_id") == course_id]

    def count(self) -> int:
        return len(self.chunks)


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client
    shutil.rmtree(_TMP_DIR, ignore_errors=True)


@pytest.fixture(autouse=True)
def fake_vector_store(monkeypatch):
    store = FakeVectorStore()
    factory = lambda: store  # noqa: E731
    monkeypatch.setattr(documents_api, "get_vector_store", factory)
    monkeypatch.setattr(courses_api, "get_vector_store", factory)
    monkeypatch.setattr(document_service, "get_vector_store", factory)
    monkeypatch.setattr(vectorstore_module, "get_vector_store", factory)
    return store


@pytest.fixture
def register(client):
    """注册一个新用户，返回 (Authorization 请求头, 用户信息)。"""

    def _register(username: str | None = None, password: str = "secret123"):
        username = username or f"user_{uuid.uuid4().hex[:8]}"
        response = client.post(
            "/api/v1/auth/register", json={"username": username, "password": password}
        )
        assert response.status_code == 201, response.text
        data = response.json()
        return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]

    return _register
