import hashlib
import hmac
import secrets

from datetime import datetime, timedelta, timezone

from fastapi import (
    Depends,
    Header,
    HTTPException
)

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.api_key import APIKey


def utc_now():
    return datetime.now(timezone.utc).replace(
        tzinfo=None
    )


def hash_api_key(raw_key: str) -> str:

    return hashlib.sha256(
        raw_key.encode("utf-8")
    ).hexdigest()


def create_api_key(
    db: Session,
    user_id: int,
    name: str,
    scopes: list[str],
    expires_in_days: int | None = 30
):

    raw_key = "em_" + secrets.token_urlsafe(32)

    expires_at = None

    if expires_in_days is not None:

        expires_at = (
            utc_now() +
            timedelta(days=expires_in_days)
        )

    record = APIKey(

        user_id=user_id,

        name=name,

        key_prefix=raw_key[:12],

        key_hash=hash_api_key(raw_key),

        scopes=scopes,

        expires_at=expires_at

    )

    db.add(record)
    db.commit()
    db.refresh(record)

    return raw_key, record


def verify_api_key(
    db: Session,
    raw_key: str
):

    if not raw_key or not raw_key.startswith("em_"):
        return None

    prefix = raw_key[:12]

    records = db.scalars(
        select(APIKey).where(
            APIKey.key_prefix == prefix,
            APIKey.revoked_at.is_(None)
        )
    ).all()

    digest = hash_api_key(raw_key)

    for record in records:

        if not hmac.compare_digest(
            record.key_hash,
            digest
        ):
            continue

        if (
            record.expires_at is not None
            and record.expires_at <= utc_now()
        ):
            return None

        record.last_used_at = utc_now()

        db.commit()

        return record

    return None


def get_api_key_record(
    x_api_key: str | None = Header(
        default=None,
        alias="X-API-Key"
    ),
    db: Session = Depends(get_db)
):

    record = verify_api_key(
        db,
        x_api_key
    )

    if record is None:

        raise HTTPException(
            status_code=401,
            detail="API Key 无效、过期或已撤销"
        )

    return record


def require_api_scopes(*required_scopes):

    def dependency(
        record: APIKey = Depends(get_api_key_record)
    ):

        if not set(required_scopes).issubset(
            set(record.scopes or [])
        ):

            raise HTTPException(
                status_code=403,
                detail="API Key 权限范围不足"
            )

        return record

    return dependency