import re
import time

import pytest

from app.core.config import settings, validate_security_settings
from app.services import chat_service, document_service


def _create_course(client, headers, name="测试课程"):
    response = client.post("/api/v1/courses", json={"name": name}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _upload_txt(client, headers, course_id, filename="笔记.txt", content="死锁产生的四个必要条件是互斥、请求与保持、不剥夺、循环等待。"):
    return client.post(
        "/api/v1/documents",
        data={"course_id": str(course_id)},
        files={"file": (filename, content.encode("utf-8"), "text/plain")},
        headers=headers,
    )


def _wait_document(client, headers, doc_id, timeout=5.0):
    """轮询文档详情直到后台入库/重建结束。"""
    deadline = time.monotonic() + timeout
    while True:
        resp = client.get(f"/api/v1/documents/{doc_id}", headers=headers)
        assert resp.status_code == 200, resp.text
        doc = resp.json()
        if doc["status"] not in ("processing", "pending") or time.monotonic() >= deadline:
            return doc
        time.sleep(0.05)


def _parse_sse(text: str) -> dict[str, list[str]]:
    events: dict[str, list[str]] = {}
    for block in re.split(r"\r?\n\r?\n", text):
        event = "message"
        data_lines: list[str] = []
        for line in block.splitlines():
            if line.startswith(":"):
                continue
            if line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].strip())
        if data_lines:
            events.setdefault(event, []).append("\n".join(data_lines))
    return events


def test_register_login_and_me(client, register):
    headers, user = register("alice_auth")
    assert user["username"] == "alice_auth"

    duplicate = client.post(
        "/api/v1/auth/register", json={"username": "alice_auth", "password": "secret123"}
    )
    assert duplicate.status_code == 409

    wrong = client.post("/api/v1/auth/login", json={"username": "alice_auth", "password": "badpass"})
    assert wrong.status_code == 401

    login = client.post("/api/v1/auth/login", json={"username": "alice_auth", "password": "secret123"})
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "alice_auth"

    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid"}).status_code == 401


def test_protected_endpoints_require_auth(client):
    assert client.get("/").status_code == 200

    get_endpoints = [
        "/api/v1/courses",
        "/api/v1/courses/1",
        "/api/v1/documents?course_id=1",
        "/api/v1/documents/1/file",
        "/api/v1/conversations",
        "/api/v1/conversations/1",
    ]
    for url in get_endpoints:
        assert client.get(url).status_code == 401, url

    assert client.post("/api/v1/courses", json={"name": "x"}).status_code == 401
    assert client.put("/api/v1/courses/1", json={"name": "x"}).status_code == 401
    assert client.delete("/api/v1/courses/1").status_code == 401
    assert client.delete("/api/v1/documents/1").status_code == 401
    assert client.post("/api/v1/documents/1/reindex").status_code == 401
    assert client.delete("/api/v1/conversations/1").status_code == 401
    upload = client.post(
        "/api/v1/documents",
        data={"course_id": "1"},
        files={"file": ("a.txt", b"hello", "text/plain")},
    )
    assert upload.status_code == 401
    chat = client.post(
        "/api/v1/chat/stream", json={"course_id": 1, "question": "你好", "conversation_id": None}
    )
    assert chat.status_code == 401


def test_document_upload_list_preview_and_delete(client, register):
    alice_headers, _ = register()
    bob_headers, _ = register()

    course = _create_course(client, alice_headers, "Alice 课程")
    course_id = course["id"]

    # 越权访问课程
    assert client.get(f"/api/v1/courses/{course_id}", headers=bob_headers).status_code == 403
    assert client.put(f"/api/v1/courses/{course_id}", json={"name": "x"}, headers=bob_headers).status_code == 403
    assert client.delete(f"/api/v1/courses/{course_id}", headers=bob_headers).status_code == 403

    # 上传：接口立即返回 processing，后台完成入库
    upload = _upload_txt(client, alice_headers, course_id)
    assert upload.status_code == 201, upload.text
    doc = upload.json()
    assert doc["filename"] == "笔记.txt"
    assert doc["status"] == "processing"
    assert doc["file_url"] == f"/api/v1/documents/{doc['id']}/file"
    assert "file_path" not in doc
    doc_id = doc["id"]
    doc = _wait_document(client, alice_headers, doc_id)
    assert doc["status"] == "ready"
    assert doc["chunk_count"] >= 1

    # 列表
    listing = client.get(f"/api/v1/documents?course_id={course_id}", headers=alice_headers)
    assert listing.status_code == 200
    assert [item["id"] for item in listing.json()] == [doc_id]
    assert client.get(f"/api/v1/documents?course_id={course_id}", headers=bob_headers).status_code == 403

    # 查看原文：需鉴权且校验归属
    assert client.get(f"/api/v1/documents/{doc_id}/file").status_code == 401
    assert client.get(f"/api/v1/documents/{doc_id}/file", headers=bob_headers).status_code == 403
    preview = client.get(f"/api/v1/documents/{doc_id}/file", headers=alice_headers)
    assert preview.status_code == 200
    assert preview.content.decode("utf-8") == "死锁产生的四个必要条件是互斥、请求与保持、不剥夺、循环等待。"
    assert preview.headers["content-type"].startswith("text/plain")
    assert "inline" in preview.headers["content-disposition"]
    assert "filename*" in preview.headers["content-disposition"]

    # 上传非法格式
    bad = client.post(
        "/api/v1/documents",
        data={"course_id": str(course_id)},
        files={"file": ("evil.exe", b"x", "application/octet-stream")},
        headers=alice_headers,
    )
    assert bad.status_code == 400

    # 删除：越权 403，本人 204 后可查不到原文
    assert client.delete(f"/api/v1/documents/{doc_id}", headers=bob_headers).status_code == 403
    deleted = client.delete(f"/api/v1/documents/{doc_id}", headers=alice_headers)
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/documents?course_id={course_id}", headers=alice_headers).json() == []
    assert client.get(f"/api/v1/documents/{doc_id}/file", headers=alice_headers).status_code == 404


def test_course_name_whitespace_rejected_and_trimmed(client, register):
    headers, _ = register()
    blank_create = client.post("/api/v1/courses", json={"name": "   "}, headers=headers)
    assert blank_create.status_code == 422

    course = _create_course(client, headers, "  操作系统  ")
    assert course["name"] == "操作系统"

    blank_update = client.put(
        f"/api/v1/courses/{course['id']}", json={"name": " \t "}, headers=headers
    )
    assert blank_update.status_code == 422

    ok_update = client.put(
        f"/api/v1/courses/{course['id']}", json={"name": "  计算机网络  "}, headers=headers
    )
    assert ok_update.status_code == 200
    assert ok_update.json()["name"] == "计算机网络"


def test_delete_course_cascades_documents_conversations_and_files(client, register, monkeypatch):
    headers, _ = register()
    course = _create_course(client, headers, "待删除课程")
    course_id = course["id"]
    upload = _upload_txt(client, headers, course_id)
    assert upload.status_code == 201, upload.text
    doc_id = upload.json()["id"]

    async def fake_stream_answer(question, hits, chat_history=None, llm=None):
        yield "回答"

    monkeypatch.setattr(chat_service, "retrieve", lambda question, course_id: [])
    monkeypatch.setattr(chat_service, "stream_answer", fake_stream_answer)
    chat = client.post(
        "/api/v1/chat/stream",
        json={"course_id": course_id, "question": "测试问题"},
        headers=headers,
    )
    assert chat.status_code == 200
    assert len(client.get("/api/v1/conversations", headers=headers).json()) == 1

    deleted = client.delete(f"/api/v1/courses/{course_id}", headers=headers)
    assert deleted.status_code == 204, deleted.text
    assert client.get(f"/api/v1/courses/{course_id}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/documents/{doc_id}/file", headers=headers).status_code == 404
    assert client.get("/api/v1/conversations", headers=headers).json() == []


def test_validate_security_settings_rejects_weak_secret(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "please-change-me")
    with pytest.raises(RuntimeError):
        validate_security_settings()

    monkeypatch.setattr(settings, "SECRET_KEY", "too-short")
    with pytest.raises(RuntimeError):
        validate_security_settings()

    monkeypatch.setattr(settings, "SECRET_KEY", "a" * 32)
    validate_security_settings()


def test_document_detail_dedup_and_pagination(client, register):
    headers, _ = register()
    course = _create_course(client, headers, "去重课程")
    course_id = course["id"]
    first = _upload_txt(client, headers, course_id)
    assert first.status_code == 201
    doc_id = first.json()["id"]

    # 文档详情接口：归属校验
    detail = client.get(f"/api/v1/documents/{doc_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["id"] == doc_id
    assert "content_hash" not in detail.json()
    other_headers, _ = register()
    assert client.get(f"/api/v1/documents/{doc_id}", headers=other_headers).status_code == 403

    # 同课程重复内容上传 -> 409；不同课程相同内容允许
    duplicate = _upload_txt(client, headers, course_id, filename="副本.txt")
    assert duplicate.status_code == 409
    other_course = _create_course(client, headers, "另一门课")
    allowed = _upload_txt(client, headers, other_course["id"])
    assert allowed.status_code == 201

    # 列表分页参数
    for index in range(2):
        resp = _upload_txt(client, headers, course_id, filename=f"分页{index}.txt", content=f"内容{index}")
        assert resp.status_code == 201
    page1 = client.get(f"/api/v1/documents?course_id={course_id}&limit=2&offset=0", headers=headers)
    page2 = client.get(f"/api/v1/documents?course_id={course_id}&limit=2&offset=2", headers=headers)
    assert page1.status_code == 200 and len(page1.json()) == 2
    assert page2.status_code == 200 and len(page2.json()) == 1
    assert client.get(f"/api/v1/documents?course_id={course_id}&limit=0", headers=headers).status_code == 422

    for index in range(3):
        _create_course(client, headers, f"分页课程{index}")
    p1 = client.get("/api/v1/courses?limit=2&offset=0", headers=headers)
    p2 = client.get("/api/v1/courses?limit=2&offset=2", headers=headers)
    assert len(p1.json()) == 2 and len(p2.json()) == 2
    assert client.get("/api/v1/courses?limit=201", headers=headers).status_code == 422


def test_document_upload_and_reindex_are_async(client, register, monkeypatch):
    headers, _ = register()
    course = _create_course(client, headers, "异步入库课程")
    course_id = course["id"]

    upload = _upload_txt(client, headers, course_id, filename="异步.txt", content="异步入库内容。")
    assert upload.status_code == 201, upload.text
    created = upload.json()
    assert created["status"] == "processing"
    doc = _wait_document(client, headers, created["id"])
    assert doc["status"] == "ready"
    assert doc["chunk_count"] >= 1

    reindex = client.post(f"/api/v1/documents/{doc['id']}/reindex", headers=headers)
    assert reindex.status_code == 200, reindex.text
    assert reindex.json()["status"] == "processing"
    rebuilt = _wait_document(client, headers, doc["id"])
    assert rebuilt["status"] == "ready"
    assert rebuilt["chunk_count"] >= 1

    def failing_ingest(*args, **kwargs):
        raise RuntimeError("embedding down")

    monkeypatch.setattr(document_service, "ingest_document", failing_ingest)
    failed_upload = _upload_txt(
        client, headers, course_id, filename="失败.txt", content="会失败的文档。"
    )
    assert failed_upload.status_code == 201, failed_upload.text
    failed_doc = _wait_document(client, headers, failed_upload.json()["id"])
    assert failed_doc["status"] == "failed"
    assert failed_doc["chunk_count"] == 0
    assert "文档入库失败：embedding down" in failed_doc["error_message"]

    failed_reindex = client.post(f"/api/v1/documents/{doc['id']}/reindex", headers=headers)
    assert failed_reindex.status_code == 200, failed_reindex.text
    assert failed_reindex.json()["status"] == "processing"
    failed_rebuild = _wait_document(client, headers, doc["id"])
    assert failed_rebuild["status"] == "failed"
    assert failed_rebuild["chunk_count"] == 0
    assert "重建索引失败：embedding down" in failed_rebuild["error_message"]


def test_question_whitespace_rejected(client, register):
    headers, _ = register()
    course = _create_course(client, headers, "空白问题课程")
    for question in ("   ", "\n\t"):
        resp = client.post(
            "/api/v1/chat/stream",
            json={"course_id": course["id"], "question": question},
            headers=headers,
        )
        assert resp.status_code == 422


def test_chat_retrieval_failure_leaves_no_orphan_conversation(client, register, monkeypatch):
    headers, _ = register()
    course = _create_course(client, headers, "检索失败课程")
    course_id = course["id"]

    def failing_retrieve(question, course_id):
        raise RuntimeError("embedding service down")

    monkeypatch.setattr(chat_service, "retrieve", failing_retrieve)
    failed = client.post(
        "/api/v1/chat/stream",
        json={"course_id": course_id, "question": "检索会失败的问题"},
        headers=headers,
    )
    assert failed.status_code == 502
    assert client.get("/api/v1/conversations", headers=headers).json() == []

    # 已有会话检索失败时，不应新增用户消息
    monkeypatch.setattr(chat_service, "retrieve", lambda question, course_id: [])
    conversations = client.get("/api/v1/conversations", headers=headers).json()
    assert conversations == []

    async def fake_stream_answer(question, hits, chat_history=None, llm=None):
        yield "正常回答"

    monkeypatch.setattr(chat_service, "stream_answer", fake_stream_answer)
    ok = client.post(
        "/api/v1/chat/stream",
        json={"course_id": course_id, "question": "正常问题"},
        headers=headers,
    )
    assert ok.status_code == 200
    conv_id = client.get("/api/v1/conversations", headers=headers).json()[0]["id"]
    assert len(client.get(f"/api/v1/conversations/{conv_id}", headers=headers).json()["messages"]) == 2

    monkeypatch.setattr(chat_service, "retrieve", failing_retrieve)
    failed_followup = client.post(
        "/api/v1/chat/stream",
        json={"course_id": course_id, "question": "追问失败", "conversation_id": conv_id},
        headers=headers,
    )
    assert failed_followup.status_code == 502
    detail = client.get(f"/api/v1/conversations/{conv_id}", headers=headers).json()
    assert len(detail["messages"]) == 2


def test_conversation_course_filter_ownership_and_time_format(client, register, monkeypatch):
    alice_headers, _ = register()
    bob_headers, _ = register()
    alice_course = _create_course(client, alice_headers, "Alice 会话课程")
    bob_course = _create_course(client, bob_headers, "Bob 会话课程")

    monkeypatch.setattr(chat_service, "retrieve", lambda question, course_id: [])

    async def fake_stream_answer(question, hits, chat_history=None, llm=None):
        yield "回答"

    monkeypatch.setattr(chat_service, "stream_answer", fake_stream_answer)
    resp = client.post(
        "/api/v1/chat/stream",
        json={"course_id": alice_course["id"], "question": "问题"},
        headers=alice_headers,
    )
    assert resp.status_code == 200

    # 查询他人课程下的会话 -> 403；不存在的课程 -> 404
    assert (
        client.get(
            f"/api/v1/conversations?course_id={alice_course['id']}", headers=bob_headers
        ).status_code
        == 403
    )
    assert client.get("/api/v1/conversations?course_id=999999", headers=bob_headers).status_code == 404
    own = client.get(
        f"/api/v1/conversations?course_id={alice_course['id']}&limit=1&offset=0",
        headers=alice_headers,
    )
    assert own.status_code == 200 and len(own.json()) == 1
    assert "+00:00" not in own.json()[0]["updated_at"]
    assert "+00:00" not in own.json()[0]["created_at"]

    conv_id = own.json()[0]["id"]
    detail = client.get(f"/api/v1/conversations/{conv_id}", headers=alice_headers)
    assert "+00:00" not in detail.json()["messages"][0]["created_at"]
    assert "+00:00" not in detail.json()["messages"][1]["created_at"]

    # 删除课程后会话一并清理（不再出现所属课程缺失的孤立会话）
    assert client.delete(f"/api/v1/courses/{alice_course['id']}", headers=alice_headers).status_code == 204
    assert client.get(f"/api/v1/conversations/{conv_id}", headers=alice_headers).status_code == 404


def test_chat_stream_and_conversation_isolation(client, register, monkeypatch):
    alice_headers, _ = register()
    bob_headers, _ = register()
    alice_course_id = _create_course(client, alice_headers, "Alice 知识库")["id"]
    bob_course_id = _create_course(client, bob_headers, "Bob 知识库")["id"]

    fake_hits = [
        {
            "content": "死锁产生的四个必要条件是互斥、请求与保持、不剥夺、循环等待。",
            "score": 0.9,
            "metadata": {"document_id": 1, "filename": "笔记.txt", "page": 1},
        }
    ]
    monkeypatch.setattr(chat_service, "retrieve", lambda question, course_id: fake_hits)

    async def fake_stream_answer(question, hits, chat_history=None, llm=None):
        yield "死锁产生的"
        yield "四个必要条件是：互斥、请求与保持、不剥夺、循环等待 [1]。"

    monkeypatch.setattr(chat_service, "stream_answer", fake_stream_answer)

    # Alice 发起问答，自动创建会话
    response = client.post(
        "/api/v1/chat/stream",
        json={"course_id": alice_course_id, "question": "死锁产生的四个必要条件是什么？"},
        headers=alice_headers,
    )
    assert response.status_code == 200, response.text
    events = _parse_sse(response.text)
    assert "meta" in events and "sources" in events and "done" in events
    assert "delta" in events
    assert "死锁产生的" in "".join(events["delta"])

    conversations = client.get("/api/v1/conversations", headers=alice_headers).json()
    assert len(conversations) == 1
    conversation_id = conversations[0]["id"]

    detail = client.get(f"/api/v1/conversations/{conversation_id}", headers=alice_headers)
    assert detail.status_code == 200
    messages = detail.json()["messages"]
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert messages[1]["sources"][0]["document_id"] == 1

    # Bob 看不到、删不掉、也用不了 Alice 的会话
    assert client.get("/api/v1/conversations", headers=bob_headers).json() == []
    assert client.get(f"/api/v1/conversations/{conversation_id}", headers=bob_headers).status_code == 403
    assert client.delete(f"/api/v1/conversations/{conversation_id}", headers=bob_headers).status_code == 403

    # 用 Alice 的会话 + Alice 的课程发起问答 -> 越权课程 403
    cross_course = client.post(
        "/api/v1/chat/stream",
        json={
            "course_id": alice_course_id,
            "question": "追问",
            "conversation_id": conversation_id,
        },
        headers=bob_headers,
    )
    assert cross_course.status_code == 403

    # 用 Alice 的会话 + Bob 的课程 -> 会话不存在 404
    cross_conversation = client.post(
        "/api/v1/chat/stream",
        json={
            "course_id": bob_course_id,
            "question": "追问",
            "conversation_id": conversation_id,
        },
        headers=bob_headers,
    )
    assert cross_conversation.status_code == 404

    # Alice 正常删除自己的会话
    assert client.delete(f"/api/v1/conversations/{conversation_id}", headers=alice_headers).status_code == 204
    assert client.get(f"/api/v1/conversations/{conversation_id}", headers=alice_headers).status_code == 404
