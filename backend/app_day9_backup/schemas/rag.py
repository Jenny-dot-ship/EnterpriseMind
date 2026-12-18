
from typing import Any

from pydantic import BaseModel, Field


class RAGAskRequest(BaseModel):
    """
    RAG 问答请求
    """

    knowledge_base_id: int = Field(
        gt=0,
        description="知识库 ID"
    )

    query: str = Field(
        min_length=1,
        max_length=2000,
        description="用户问题"
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=10,
        description="检索数量"
    )


class RAGSource(BaseModel):
    """
    答案来源
    """

    citation: str

    document_id: int | None = None

    chunk_id: int | None = None

    chunk_index: int | None = None

    content: str

    source_location: dict[str, Any] = Field(
        default_factory=dict
    )


class RAGAskResponse(BaseModel):
    """
    RAG 问答响应
    """

    answer: str

    sources: list[RAGSource]

    source_count: int
