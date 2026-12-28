from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

SYSTEM_PROMPT = """你是一名严谨的专业课程学习助手。请仅依据下面提供的【参考资料】回答学生的问题，并遵守以下要求：
1. 回答必须基于【参考资料】，不要编造资料中没有的内容。
2. 在引用资料的结论后标注来源编号，例如 [1]、[2]，编号必须与【参考资料】中的编号一致。
3. 如果参考资料不足以回答问题，请明确说明“根据现有课程资料无法确定”，只回答资料能够确认的部分。
4. 使用中文作答，条理清晰，必要时分点说明；公式可使用 LaTeX。
5. 不要提及“参考资料片段”之类的内部处理细节，直接面向学生回答。

【参考资料】
{context}
"""

course_qa_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        MessagesPlaceholder("chat_history"),
        ("human", "{question}"),
    ]
)


def format_context(hits: list[dict]) -> str:
    """把检索结果格式化为带编号 [1][2]... 的上下文文本，供 Prompt 使用。"""
    if not hits:
        return "（未检索到相关课程资料）"
    parts: list[str] = []
    for index, hit in enumerate(hits, start=1):
        metadata = hit.get("metadata") or {}
        filename = metadata.get("filename") or "未知文件"
        page = metadata.get("page")
        header = f"[{index}] 来源：{filename}" + (f"（第 {page} 页）" if page else "")
        parts.append(f"{header}\n{hit['content']}")
    return "\n\n".join(parts)


def format_sources(hits: list[dict]) -> list[dict]:
    """整理引用来源列表，与回答中的 [1][2] 编号一一对应。"""
    sources: list[dict] = []
    for index, hit in enumerate(hits, start=1):
        metadata = hit.get("metadata") or {}
        sources.append(
            {
                "index": index,
                "document_id": metadata.get("document_id"),
                "filename": metadata.get("filename"),
                "page": metadata.get("page"),
                "content": hit.get("content", ""),
                "score": hit.get("score"),
            }
        )
    return sources
