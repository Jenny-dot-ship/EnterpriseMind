from datetime import datetime, timedelta, timezone

import jwt

from pwdlib import PasswordHash

from app.core.config import settings


# 密码哈希工具
password_hash = PasswordHash.recommended()


# 密码加密
def hash_password(password: str) -> str:

    return password_hash.hash(password)


# 密码验证
def verify_password(
    plain_password: str,
    hashed_password: str
) -> bool:

    return password_hash.verify(
        plain_password,
        hashed_password
    )


# 创建 JWT Token
def create_access_token(subject: str) -> str:

    now = datetime.now(timezone.utc)

    expire = now + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": subject,
        "iat": now,
        "exp": expire
    }

    token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM
    )

    return token


# 解析 JWT Token
def decode_access_token(token: str):

    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM]
    )

    return payload