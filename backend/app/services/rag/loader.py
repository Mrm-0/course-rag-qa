from pathlib import Path

import docx
import markdown as md
from langchain_core.documents import Document
from pptx import Presentation
from pypdf import PdfReader

from app.utils.files import SUPPORTED_EXTENSIONS, get_file_extension
from app.utils.text import html_to_text, read_text_file


class UnsupportedFileTypeError(ValueError):
    pass


def _load_pdf(path: Path, filename: str) -> list[Document]:
    reader = PdfReader(str(path))
    docs: list[Document] = []
    for page_no, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            docs.append(
                Document(
                    page_content=text,
                    metadata={"filename": filename, "file_type": "pdf", "page": page_no},
                )
            )
    return docs


def _load_docx(path: Path, filename: str) -> list[Document]:
    document = docx.Document(str(path))
    parts = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    text = "\n".join(parts).strip()
    if not text:
        return []
    return [Document(page_content=text, metadata={"filename": filename, "file_type": "docx", "page": 1})]


def _load_pptx(path: Path, filename: str) -> list[Document]:
    presentation = Presentation(str(path))
    docs: list[Document] = []
    for slide_no, slide in enumerate(presentation.slides, start=1):
        parts: list[str] = []
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False) and shape.text_frame is not None:
                text = shape.text_frame.text.strip()
                if text:
                    parts.append(text)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if cells:
                        parts.append(" | ".join(cells))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                parts.append(f"备注：{notes}")
        text = "\n".join(parts).strip()
        if text:
            docs.append(
                Document(
                    page_content=text,
                    metadata={"filename": filename, "file_type": "pptx", "page": slide_no},
                )
            )
    return docs


def _load_markdown(path: Path, filename: str) -> list[Document]:
    raw = read_text_file(path)
    html = md.markdown(raw, extensions=["tables", "fenced_code"])
    text = html_to_text(html)
    if not text:
        return []
    return [Document(page_content=text, metadata={"filename": filename, "file_type": "markdown", "page": 1})]


def _load_txt(path: Path, filename: str) -> list[Document]:
    text = read_text_file(path).strip()
    if not text:
        return []
    return [Document(page_content=text, metadata={"filename": filename, "file_type": "txt", "page": 1})]


def load_document(file_path: str | Path, filename: str | None = None) -> list[Document]:
    """按后缀加载 PDF / Word / PPT / Markdown / TXT，返回带元数据的 LangChain Document 列表。"""
    path = Path(file_path)
    ext = get_file_extension(path.name)
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFileTypeError(f"不支持的文件类型：{ext}")
    if not path.is_file():
        raise FileNotFoundError(f"文件不存在：{path}")

    source_name = filename or path.name
    if ext == ".pdf":
        docs = _load_pdf(path, source_name)
    elif ext == ".docx":
        docs = _load_docx(path, source_name)
    elif ext == ".pptx":
        docs = _load_pptx(path, source_name)
    elif ext in (".md", ".markdown"):
        docs = _load_markdown(path, source_name)
    else:
        docs = _load_txt(path, source_name)

    for doc in docs:
        doc.metadata.setdefault("filename", source_name)
    return docs
