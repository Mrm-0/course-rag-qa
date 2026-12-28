from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import settings

DEFAULT_SEPARATORS = [
    "\n\n",
    "\n",
    "。",
    "！",
    "？",
    "；",
    ". ",
    ", ",
    " ",
    "",
]


def get_text_splitter(
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> RecursiveCharacterTextSplitter:
    size = chunk_size if chunk_size is not None else settings.CHUNK_SIZE
    overlap = chunk_overlap if chunk_overlap is not None else settings.CHUNK_OVERLAP
    return RecursiveCharacterTextSplitter(
        chunk_size=size,
        chunk_overlap=overlap,
        separators=DEFAULT_SEPARATORS,
        length_function=len,
    )


def split_documents(
    docs: list[Document],
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[Document]:
    """将已加载的 Document 切分为带 chunk_index 元数据的片段，过滤空白片段。"""
    if not docs:
        return []
    splitter = get_text_splitter(chunk_size, chunk_overlap)
    chunks = [
        chunk
        for chunk in splitter.split_documents(docs)
        if chunk.page_content and chunk.page_content.strip()
    ]
    for index, chunk in enumerate(chunks):
        chunk.page_content = chunk.page_content.strip()
        chunk.metadata["chunk_index"] = index
    return chunks
