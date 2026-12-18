
from pydantic import BaseModel, Field


class RAGAskRequest(BaseModel):

    knowledge_base_id: int = Field(gt=0)

    question: str = Field(
        min_length=1,
        max_length=4000
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=10
    )
