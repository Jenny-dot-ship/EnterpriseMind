import redis

from redis.exceptions import RedisError

from fastapi import (
    Request,
    Depends,
    HTTPException
)

from app.core.config import settings
from app.api.deps import get_current_user
from app.models.user import User


_redis_client = None


LUA_SCRIPT = """
local current = redis.call('INCR', KEYS[1])

if current == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end

local ttl = redis.call('TTL', KEYS[1])

return {current, ttl}
"""


def get_redis_client():

    global _redis_client

    if _redis_client is None:

        _redis_client = redis.Redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3
        )

    return _redis_client


def check_rate_limit(
    key: str,
    limit: int,
    window: int
):

    try:

        client = get_redis_client()

        result = client.eval(
            LUA_SCRIPT,
            1,
            key,
            window
        )

        count = int(result[0])

        ttl = max(
            int(result[1]),
            1
        )

    except RedisError as e:

        raise HTTPException(
            status_code=503,
            detail="限流服务暂时不可用"
        ) from e

    if count > limit:

        raise HTTPException(
            status_code=429,
            detail="请求过于频繁，请稍后重试",
            headers={
                "Retry-After": str(ttl)
            }
        )


def rate_limit_ip(
    name: str,
    limit: int,
    window: int
):

    def dependency(
        request: Request
    ):

        ip = (
            request.client.host
            if request.client
            else "unknown"
        )

        check_rate_limit(
            key=f"rate:{name}:ip:{ip}",
            limit=limit,
            window=window
        )

    return dependency


def rate_limit_user(
    name: str,
    limit: int,
    window: int
):

    def dependency(
        request: Request,
        current_user: User = Depends(
            get_current_user
        )
    ):

        check_rate_limit(
            key=(
                f"rate:{name}:user:"
                f"{current_user.id}"
            ),
            limit=limit,
            window=window
        )

    return dependency