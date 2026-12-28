from fastapi import APIRouter

from app.api.v1 import auth, chat, courses, documents, history

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(courses.router)
api_router.include_router(documents.router)
api_router.include_router(chat.router)
api_router.include_router(history.router)
