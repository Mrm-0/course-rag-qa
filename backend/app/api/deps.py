import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import Course, User

bearer_scheme = HTTPBearer(auto_error=False)

_credentials_exception = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="登录已过期或令牌无效，请重新登录",
    headers={"WWW-Authenticate": "Bearer"},
)


def _extract_user_id(token: str) -> int | None:
    try:
        payload = decode_access_token(token)
        subject = payload.get("sub")
        return int(subject) if subject is not None else None
    except (jwt.InvalidTokenError, TypeError, ValueError):
        return None


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未登录或缺少访问令牌",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user_id = _extract_user_id(credentials.credentials)
    if user_id is None:
        raise _credentials_exception
    user = await db.get(User, user_id)
    if user is None:
        raise _credentials_exception
    return user


async def get_current_user_optional(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    if credentials is None or not credentials.credentials:
        return None
    user_id = _extract_user_id(credentials.credentials)
    if user_id is None:
        return None
    return await db.get(User, user_id)


async def get_owned_course(course_id: int, db: AsyncSession, user: User) -> Course:
    """获取当前用户拥有的课程；不存在返回 404，非本人课程返回 403。"""
    course = await db.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="课程不存在")
    if course.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该课程")
    return course
