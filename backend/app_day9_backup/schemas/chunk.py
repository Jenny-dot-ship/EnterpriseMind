from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ChunkPublic(BaseModel):
    id: int
    document_id: int
    knowledge_base_id: int
    user_id: int
    chunk_index: int
    content: str
    source_location: dict[str, Any]
    char_count: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentProcessResult(BaseModel):
    document_id: int
    status: str
    chunk_count: int
    message: str
