
from typing import Any

from pydantic import BaseModel, Field, field_validator


class RetrievalRequest(BaseModel):

    knowledge_base_id: int = Field(gt=0)

    query: str = Field(
        min_length=1,
        max_length=2000
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=20
    )

    @field_validator("query")
    @classmethod
    def validate_query(cls, value):

        value = value.strip()

        if not value:
            raise ValueError("检索问题不能为空")

        return value


class RetrievalResult(BaseModel):

    chunk_id: int
    document_id: int
    chunk_index: int

    content: str

    score: float

    vector_score: float | None = None

    bm25_rank: int | None = None

    source_location: dict[str, Any] = Field(
        default_factory=dict
    )


class RetrievalResponse(BaseModel):

    query: str

    results: list[RetrievalResult]

    total: int
