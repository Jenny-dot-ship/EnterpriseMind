from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
    status
)

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db

from app.api.deps import get_current_user

from app.models.user import User
from app.models.api_key import APIKey

from app.schemas.api_key import APIKeyCreate

from app.security.api_key import (
    create_api_key,
    utc_now,
    get_api_key_record
)


router = APIRouter(
    prefix="/api-keys",
    tags=["API Key 管理"]
)


ALLOWED_SCOPES = {
    "mcp:search",
    "mcp:kb:read"
}


@router.post("", status_code=201)
def create_key(
    data: APIKeyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    scopes = set(data.scopes)

    if not scopes or not scopes.issubset(ALLOWED_SCOPES):

        raise HTTPException(
            status_code=422,
            detail="申请的 API Key 权限范围不合法"
        )

    raw_key, record = create_api_key(
        db=db,
        user_id=current_user.id,
        name=data.name.strip(),
        scopes=list(scopes),
        expires_in_days=data.expires_in_days
    )

    return {
        "message": "API Key 创建成功，请立即保存",
        "id": record.id,
        "name": record.name,
        "api_key": raw_key,
        "scopes": record.scopes,
        "expires_at": record.expires_at
    }


@router.get("")
def list_keys(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    records = db.scalars(
        select(APIKey).where(
            APIKey.user_id == current_user.id
        ).order_by(APIKey.created_at.desc())
    ).all()

    return [
        {
            "id": item.id,
            "name": item.name,
            "key_prefix": item.key_prefix,
            "scopes": item.scopes,
            "expires_at": item.expires_at,
            "revoked_at": item.revoked_at,
            "created_at": item.created_at
        }
        for item in records
    ]


@router.delete("/{key_id}", status_code=204)
def revoke_key(
    key_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    record = db.scalar(
        select(APIKey).where(
            APIKey.id == key_id,
            APIKey.user_id == current_user.id
        )
    )

    if record is None:

        raise HTTPException(
            status_code=404,
            detail="API Key 不存在"
        )

    record.revoked_at = utc_now()

    db.commit()

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )


@router.get("/verify")
def verify_key(
    record: APIKey = Depends(get_api_key_record)
):

    return {
        "valid": True,
        "user_id": record.user_id,
        "scopes": record.scopes
    }