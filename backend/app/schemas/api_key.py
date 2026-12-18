from pydantic import BaseModel, Field


class APIKeyCreate(BaseModel):

    name: str = Field(
        min_length=1,
        max_length=100
    )

    scopes: list[str] = Field(
        default_factory=lambda: ["mcp:search"]
    )

    expires_in_days: int | None = Field(
        default=30,
        ge=1,
        le=365
    )