
from typing import Any

from app.services.llm_service import generate_answer


def get_value(
    item: Any,
    key: str,
    default=None
):
    """
    兼容字典和 SQLAlchemy 对象
    """

    if isinstance(item, dict):
        return item.get(key, default)

    return getattr(item, key, default)


def build_conversation_messages(
    question: str,
    history: list,
    retrieved_chunks: list
):
    """
    构建多轮对话 Prompt
    """

    system_prompt = """
你是 EnterpriseMind 企业智能知识库助手。

你的任务是根据企业知识库资料回答用户问题。

必须遵循以下规则：

1. 优先依据检索到的企业知识库资料回答。
2. 不允许编造企业制度、数据和事实。
3. 如果资料不足，明确告诉用户资料不足。
4. 可以结合历史对话理解用户的指代。
5. 历史对话不能代替知识库证据。
6. 回答应当准确、清晰、简洁。
7. 不要输出虚构的文档引用编号。

请使用中文回答。
"""

    messages = [
        {
            "role": "system",
            "content": system_prompt
        }
    ]

    # 1. 添加历史消息
    for item in history:

        role = get_value(item, "role")
        content = get_value(item, "content", "")

        if role in ["user", "assistant"] and content:

            messages.append({
                "role": role,
                "content": content
            })

    # 2. 整理检索结果
    context_parts = []

    for index, chunk in enumerate(
        retrieved_chunks,
        start=1
    ):

        content = get_value(
            chunk,
            "content",
            ""
        )

        if not content:
            continue

        context_parts.append(
            f"""
[资料 {index}]
文档ID：{get_value(chunk, 'document_id')}
文本块ID：{get_value(chunk, 'chunk_id')}
内容：
{content}
"""
        )

    context = "\n\n".join(context_parts)

    # 3. 构建当前问题
    current_prompt = f"""
以下是当前问题的知识库检索资料：

{context}

用户当前问题：

{question}

请结合历史对话理解问题，并严格依据本次检索到的资料回答。
如果资料无法支持答案，请明确说明。
"""

    messages.append({
        "role": "user",
        "content": current_prompt
    })

    return messages


def build_sources(retrieved_chunks: list):
    """
    整理引用来源
    """

    sources = []

    for index, chunk in enumerate(
        retrieved_chunks,
        start=1
    ):

        sources.append({

            "citation": f"[{index}]",

            "document_id": get_value(
                chunk,
                "document_id"
            ),

            "chunk_id": get_value(
                chunk,
                "chunk_id"
            ),

            "chunk_index": get_value(
                chunk,
                "chunk_index"
            ),

            "content": get_value(
                chunk,
                "content",
                ""
            ),

            "source_location": get_value(
                chunk,
                "source_location",
                {}
            ) or {}

        })

    return sources


def generate_conversation_answer(
    question: str,
    history: list,
    retrieved_chunks: list
):
    """
    多轮 RAG 问答
    """

    # 1. 没有检索资料
    if not retrieved_chunks:

        return {
            "answer": "当前知识库中没有检索到相关资料，暂时无法回答。",
            "sources": [],
            "source_count": 0
        }

    # 2. 构建多轮 Prompt
    messages = build_conversation_messages(
        question=question,
        history=history,
        retrieved_chunks=retrieved_chunks
    )

    # 3. 调用 GLM
    answer = generate_answer(
        messages,
        max_tokens=1024
    )

    # 4. 整理来源
    sources = build_sources(
        retrieved_chunks
    )

    return {
        "answer": answer,
        "sources": sources,
        "source_count": len(sources)
    }
