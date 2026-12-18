from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentPublic(BaseModel):

    id: int

    knowledge_base_id: int

    user_id: int

    original_filename: str

    file_type: str

    file_size: int

    status: str

    error_message: str | None

    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )