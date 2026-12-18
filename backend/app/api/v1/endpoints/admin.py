from fastapi import APIRouter, Depends

from app.models.user import User
from app.security.rbac import require_roles

router = APIRouter(
    prefix="/admin",
    tags=["管理员管理"]
)


@router.get("/security-check")
def security_check(
    current_user: User = Depends(
        require_roles("admin")
    )
):

    return {
        "message": "管理员权限验证成功",
        "user_id": current_user.id,
        "role": current_user.role
    }