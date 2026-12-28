import re
from html.parser import HTMLParser
from pathlib import Path

_BLOCK_TAGS = {
    "br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
    "blockquote", "pre", "table", "ul", "ol", "hr",
}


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


def html_to_text(html: str) -> str:
    """将 HTML 转为纯文本，忽略 script/style，保留段落换行。"""
    extractor = _HTMLTextExtractor()
    extractor.feed(html)
    return extractor.get_text()


def read_text_file(path: str | Path) -> str:
    """读取文本文件并自动尝试 utf-8-sig / gbk 编码（兼容 Windows 中文文件）。"""
    raw = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "gbk"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def truncate_text(text: str, max_length: int) -> str:
    """去除首尾空白并截断到指定长度。"""
    text = text.strip()
    return text if len(text) <= max_length else text[:max_length]
