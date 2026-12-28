from fastapi import FastAPI
from fastapi.responses import PlainTextResponse

app = FastAPI(title="课程知识库问答系统")


@app.get("/", response_class=PlainTextResponse)
async def health() -> str:
    return "OK"
