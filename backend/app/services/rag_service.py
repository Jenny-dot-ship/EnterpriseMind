
from typing import Any

from app.services.llm_service import generate_answer
from app.services.prompt_service import build_rag_messages


def get_chunk_value(
    chunk: Any,
    key: str,
    default=None
):
    """
    兼容字典和 SQLAlchemy 对象
    """
    if isinstance(chunk, dict):
        return chunk.get(key, default)

    return getattr(chunk, key, default)


def generate_rag_answer(
    question: str,
    retrieved_chunks: list
) -> dict:
    """
    RAG 完整问答流程：

    1. 接收混合检索结果
    2. 构建 Prompt
    3. 调用 GLM
    4. 整理引用来源
    5. 返回标准响应
    """

    # 1. 没有检索结果
    if not retrieved_chunks:
        return {
            "answer": "当前知识库中没有检索到相关资料，暂时无法回答。",
            "sources": [],
            "source_count": 0
        }

    # 2. 构建 Prompt
    messages = build_rag_messages(
        question,
        retrieved_chunks
    )

    # 3. 调用 GLM
    answer = generate_answer(
        messages,
        max_tokens=1024
    )

    # 4. 整理引用来源
    sources = []

    for index, chunk in enumerate(
        retrieved_chunks,
        start=1
    ):

        source = {
            "citation": f"[{index}]",

            "document_id": get_chunk_value(
                chunk,
                "document_id"
            ),

            "chunk_id": get_chunk_value(
                chunk,
                "chunk_id"
            ),

            "chunk_index": get_chunk_value(
                chunk,
                "chunk_index"
            ),

            "content": get_chunk_value(
                chunk,
                "content",
                ""
            ) or "",

            "source_location": get_chunk_value(
                chunk,
                "source_location",
                {}
            ) or {}
        }

        sources.append(source)

    # 5. 返回与 RAGAskResponse 完全对应的结构
    return {
        "answer": answer,
        "sources": sources,
        "source_count": len(sources)
    }
