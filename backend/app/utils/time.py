from datetime import datetime, timezone


def utcnow() -> datetime:
    """返回不带时区信息的 UTC 当前时间，与 SQLite 读出的 naive datetime 保持一致。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)
