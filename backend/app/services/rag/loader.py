import re
from html.parser import HTMLParser
from pathlib import Path

import docx
import markdown as md
from langchain_core.documents import Document
from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".md", ".markdown", ".txt"}

_BLOCK_TAGS = {
    "br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
    "blockquote", "pre", "table", "ul", "ol", "hr",
}


class UnsupportedFileTypeError(ValueError):
    pass


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []
        self._skip = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip = True
        elif tag in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip = False
        elif tag in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self._parts.append(data)

    def get_text(self) -> str:
        text = "".join(self._parts)
        text = re.sub(r"[ \t]+\n", "\n", text)
        text = re.sub(r"\n{2,}", "\n\n", text)
        return text.strip()


def _read_text(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "gbk"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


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


def _load_markdown(path: Path, filename: str) -> list[Document]:
    raw = _read_text(path)
    html = md.markdown(raw, extensions=["tables", "fenced_code"])
    extractor = _HTMLTextExtractor()
    extractor.feed(html)
    text = extractor.get_text()
    if not text:
        return []
    return [Document(page_content=text, metadata={"filename": filename, "file_type": "markdown", "page": 1})]


def _load_txt(path: Path, filename: str) -> list[Document]:
    text = _read_text(path).strip()
    if not text:
        return []
    return [Document(page_content=text, metadata={"filename": filename, "file_type": "txt", "page": 1})]


def load_document(file_path: str | Path, filename: str | None = None) -> list[Document]:
    """按后缀加载 PDF / Word / Markdown / TXT，返回带元数据的 LangChain Document 列表。"""
    path = Path(file_path)
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFileTypeError(f"不支持的文件类型：{ext}")
    if not path.is_file():
        raise FileNotFoundError(f"文件不存在：{path}")

    source_name = filename or path.name
    if ext == ".pdf":
        docs = _load_pdf(path, source_name)
    elif ext == ".docx":
        docs = _load_docx(path, source_name)
    elif ext in (".md", ".markdown"):
        docs = _load_markdown(path, source_name)
    else:
        docs = _load_txt(path, source_name)

    for doc in docs:
        doc.metadata.setdefault("filename", source_name)
    return docs
