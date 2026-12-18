from fastapi import APIRouter, Depends

from app.api.deps import get_current_user

from app.models.user import User

from app.schemas.user import UserPublic


router = APIRouter(
    prefix="/users",
    tags=["用户管理"]
)


@router.get(
    "/me",
    response_model=UserPublic
)
def get_me(
    current_user: User = Depends(get_current_user)
):

    return current_user