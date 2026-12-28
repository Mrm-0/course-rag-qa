from typing import AsyncIterator

from langchain_core.messages import BaseMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import Runnable
from langchain_openai import ChatOpenAI

from app.core.config import settings
from app.services.rag.prompt import course_qa_prompt, format_context


def get_llm(streaming: bool = True, temperature: float | None = None) -> ChatOpenAI:
    if not settings.LLM_API_KEY:
        raise ValueError("缺少 LLM_API_KEY，请在 backend/.env 中配置")
    return ChatOpenAI(
        model=settings.LLM_MODEL,
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL,
        temperature=settings.LLM_TEMPERATURE if temperature is None else temperature,
        streaming=streaming,
    )


def build_rag_chain(llm: Runnable | None = None) -> Runnable:
    """LCEL 链：Prompt（文档上下文 + 历史 + 问题） → LLM → 纯文本输出。"""
    model = llm or get_llm(streaming=True)
    return course_qa_prompt | model | StrOutputParser()


async def stream_answer(
    question: str,
    hits: list[dict],
    chat_history: list[BaseMessage] | None = None,
    llm: Runnable | None = None,
) -> AsyncIterator[str]:
    """流式生成回答，逐 token 产出文本增量。"""
    chain = build_rag_chain(llm)
    payload = {
        "context": format_context(hits),
        "question": question,
        "chat_history": chat_history or [],
    }
    async for token in chain.astream(payload):
        if token:
            yield token


async def generate_answer(
    question: str,
    hits: list[dict],
    chat_history: list[BaseMessage] | None = None,
    llm: Runnable | None = None,
) -> str:
    chain = build_rag_chain(llm)
    payload = {
        "context": format_context(hits),
        "question": question,
        "chat_history": chat_history or [],
    }
    return await chain.ainvoke(payload)
