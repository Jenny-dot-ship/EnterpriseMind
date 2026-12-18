from datetime import datetime

from pydantic import (
    BaseModel,
    Field,
    ConfigDict
)


# 创建知识库
class KnowledgeBaseCreate(BaseModel):

    name: str = Field(
        min_length=1,
        max_length=100
    )

    description: str | None = Field(
        default=None,
        max_length=1000
    )


# 修改知识库
class KnowledgeBaseUpdate(BaseModel):

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    description: str | None = Field(
        default=None,
        max_length=1000
    )


# 知识库响应
class KnowledgeBasePublic(BaseModel):

    id: int

    user_id: int

    name: str

    description: str | None

    created_at: datetime

    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )