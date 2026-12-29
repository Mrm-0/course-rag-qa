import pytest
from langchain_core.documents import Document

from app.services.rag.loader import UnsupportedFileTypeError, load_document
from app.services.rag.prompt import format_context, format_sources
from app.services.rag.retriever import fuse_rankings
from app.services.rag.splitter import split_documents


def test_split_documents_assigns_chunk_index_and_filters_blank():
    docs = [
        Document(page_content="第一段内容。" * 30, metadata={"filename": "a.txt", "page": 1}),
        Document(page_content="   ", metadata={"filename": "a.txt", "page": 2}),
    ]
    chunks = split_documents(docs, chunk_size=50, chunk_overlap=0)
    assert chunks
    assert all(chunk.page_content.strip() for chunk in chunks)
    assert [chunk.metadata["chunk_index"] for chunk in chunks] == list(range(len(chunks)))
    assert all(chunk.metadata["filename"] == "a.txt" for chunk in chunks)


def test_fuse_rankings_merges_duplicate_chunks_and_sorts_by_rrf():
    dense = [
        {"id": "a", "content": "A", "metadata": {}, "score": 0.9},
        {"id": "b", "content": "B", "metadata": {}, "score": 0.8},
    ]
    bm25 = [
        {"id": "b", "content": "B", "metadata": {}, "score": 5.0},
        {"id": "c", "content": "C", "metadata": {}, "score": 3.0},
    ]
    fused = fuse_rankings({"dense": dense, "bm25": bm25}, rrf_k=60)
    assert [item["id"] for item in fused] == ["b", "a", "c"]
    merged_b = fused[0]
    assert set(merged_b["routes"]) == {"dense", "bm25"}
    assert merged_b["route_scores"] == {"dense": 0.8, "bm25": 5.0}
    assert merged_b["rrf_score"] > fused[1]["rrf_score"]


def test_format_context_and_sources_keep_indexes_aligned():
    hits = [
        {
            "content": "死锁的四个必要条件",
            "score": 0.88,
            "metadata": {"document_id": 3, "filename": "os.md", "page": 2},
        },
        {"content": "无元数据片段", "score": None, "metadata": {}},
    ]
    context = format_context(hits)
    assert "[1] 来源：os.md（第 2 页）" in context
    assert "[2] 来源：未知文件" in context

    sources = format_sources(hits)
    assert [source["index"] for source in sources] == [1, 2]
    assert sources[0]["document_id"] == 3
    assert sources[0]["filename"] == "os.md"
    assert sources[0]["page"] == 2
    assert sources[0]["score"] == 0.88
    assert format_context([]) == "（未检索到相关课程资料）"


def test_load_document_txt_and_markdown(tmp_path):
    txt = tmp_path / "notes.txt"
    txt.write_text("操作系统笔记\n死锁条件", encoding="utf-8")
    docs = load_document(txt, "操作系统笔记.txt")
    assert len(docs) == 1
    assert "操作系统笔记" in docs[0].page_content
    assert docs[0].metadata["filename"] == "操作系统笔记.txt"
    assert docs[0].metadata["file_type"] == "txt"

    md = tmp_path / "notes.md"
    md.write_text("# 标题\n\n正文内容", encoding="utf-8")
    md_docs = load_document(md, "笔记.md")
    assert md_docs
    assert "正文内容" in md_docs[0].page_content
    assert md_docs[0].metadata["file_type"] == "markdown"


def test_load_document_pptx_slides(tmp_path):
    from pptx import Presentation

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "操作系统概述"
    slide.placeholders[1].text = "进程与线程的区别"
    pptx_path = tmp_path / "课程讲义.pptx"
    prs.save(pptx_path)

    docs = load_document(pptx_path, "课程讲义.pptx")
    assert len(docs) == 1
    assert "操作系统概述" in docs[0].page_content
    assert "进程与线程的区别" in docs[0].page_content
    assert docs[0].metadata["file_type"] == "pptx"
    assert docs[0].metadata["page"] == 1


def test_load_document_rejects_unsupported_and_missing(tmp_path):
    unsupported = tmp_path / "a.exe"
    unsupported.write_bytes(b"x")
    with pytest.raises(UnsupportedFileTypeError):
        load_document(unsupported, "a.exe")

    with pytest.raises(FileNotFoundError):
        load_document(tmp_path / "missing.txt", "missing.txt")
