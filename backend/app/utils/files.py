import hashlib
import uuid
from pathlib import Path

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".pptx", ".md", ".markdown", ".txt"}
MAX_UPLOAD_SIZE = 50 * 1024 * 1024

_MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".md": "text/markdown; charset=utf-8",
    ".markdown": "text/markdown; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
}


class FileValidationError(ValueError):
    """上传文件校验失败，携带对应 HTTP 状态码与提示信息。"""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def sanitize_filename(filename: str | None) -> str:
    return Path(filename or "").name


def get_file_extension(filename: str) -> str:
    return Path(filename).suffix.lower()


def get_media_type(filename: str) -> str:
    """按扩展名返回 MIME 类型，用于浏览器内联预览原文。"""
    return _MEDIA_TYPES.get(get_file_extension(filename), "application/octet-stream")


def compute_content_hash(content: bytes) -> str:
    """计算文件内容 SHA-256，用于同课程内重复文件检测。"""
    return hashlib.sha256(content).hexdigest()


def supported_extensions_text() -> str:
    return ", ".join(sorted(SUPPORTED_EXTENSIONS))


def is_supported_file(filename: str) -> bool:
    return bool(filename) and get_file_extension(filename) in SUPPORTED_EXTENSIONS


def validate_upload(original_filename: str | None, content: bytes) -> tuple[str, str]:
    """校验上传文件名、扩展名、内容是否为空及大小限制，返回 (规范化文件名, 小写扩展名)。"""
    original_name = sanitize_filename(original_filename)
    ext = get_file_extension(original_name)
    if not original_name or ext not in SUPPORTED_EXTENSIONS:
        raise FileValidationError(f"仅支持 {supported_extensions_text()} 格式的文件", 400)
    if not content:
        raise FileValidationError("文件内容为空", 400)
    if len(content) > MAX_UPLOAD_SIZE:
        raise FileValidationError("文件大小超过 50MB 限制", 413)
    return original_name, ext


def save_upload_file(upload_dir: Path, ext: str, content: bytes) -> tuple[str, Path]:
    """以 UUID 文件名保存上传内容，返回 (存储文件名, 文件路径)。"""
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    file_path = upload_dir / stored_name
    file_path.write_bytes(content)
    return stored_name, file_path


def remove_file_quietly(file_path: str | Path) -> None:
    """删除文件；文件不存在或无权限删除时不抛异常。"""
    try:
        Path(file_path).unlink(missing_ok=True)
    except OSError:
        pass
