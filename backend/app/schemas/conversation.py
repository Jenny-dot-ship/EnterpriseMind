
from typing import Any

from pydantic import BaseModel, Field, ConfigDict

from app.schemas.rag import RAGSource


class ConversationCreate(BaseModel):

    knowledge_base_id: int = Field(gt=0)

    title: str | None = Field(
        default=None,
        max_length=255
    )


class ConversationPublic(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    knowledge_base_id: int | None
    title: str | None
    created_at: Any
    updated_at: Any


class MessagePublic(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    role: str
    content: str
    citations: list[dict[str, Any]] | None = None
    created_at: Any


class ConversationChatRequest(BaseModel):

    query: str = Field(
        min_length=1,
        max_length=2000
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=10
    )


class ConversationChatResponse(BaseModel):

    conversation_id: int

    user_message_id: int

    assistant_message_id: int

    answer: str

    sources: list[RAGSource]

    source_count: int
