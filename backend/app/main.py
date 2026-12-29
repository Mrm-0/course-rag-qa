from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

from app.api.v1.router import api_router
from app.core.config import settings, validate_security_settings
from app.core.logging import RequestLoggingMiddleware, get_logger, setup_logging
from app.db.init_db import init_db, recover_interrupted_documents

setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_security_settings()
    await init_db()
    recovered = await recover_interrupted_documents()
    if recovered:
        logger.warning("已将 %s 个中断的文档入库任务标记为失败", recovered)
    logger.info("应用启动完成，数据库已初始化")
    yield
    logger.info("应用正在关闭")


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestLoggingMiddleware)

app.include_router(api_router, prefix="/api/v1")


@app.get("/", response_class=PlainTextResponse)
async def health() -> str:
    return "OK"
