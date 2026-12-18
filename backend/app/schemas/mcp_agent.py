
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.rag import RAGSource


class MCPAgentChatRequest(BaseModel):

    knowledge_base_id: int = Field(
        gt=0
    )

    query: str = Field(
        min_length=1,
        max_length=2000
    )

    conversation_id: int | None = Field(
        default=None,
        gt=0
    )


class MCPAgentChatResponse(BaseModel):

    conversation_id: int

    answer: str

    sources: list[RAGSource] = Field(
        default_factory=list
    )

    source_count: int

    tool_calls: list[dict[str, Any]] = Field(
        default_factory=list
    )
