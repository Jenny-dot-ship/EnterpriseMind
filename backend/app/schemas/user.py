from datetime import datetime

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict
)


# 用户注册请求
class UserRegister(BaseModel):

    username: str = Field(
        min_length=3,
        max_length=50
    )

    email: EmailStr

    password: str = Field(
        min_length=8,
        max_length=128
    )


# 用户登录请求
class UserLogin(BaseModel):

    email: EmailStr

    password: str


# 用户信息响应
class UserPublic(BaseModel):

    id: int

    username: str

    email: EmailStr

    is_active: bool

    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


# Token 响应
class Token(BaseModel):

    access_token: str

    token_type: str = "bearer"