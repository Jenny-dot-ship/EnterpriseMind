from fastapi import Depends, HTTPException, status

from app.api.deps import get_current_user
from app.models.user import User
from app.security.audit import audit_event


def require_roles(*allowed_roles: str):

    def dependency(
        current_user: User = Depends(get_current_user)
    ):

        if not getattr(current_user, "is_active", True):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="账号已被禁用"
            )

        role = getattr(current_user, "role", "user")

        if role not in allowed_roles:

            audit_event(
                event="permission_denied",
                user_id=current_user.id,
                detail="RBAC role check failed"
            )

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="没有权限执行此操作"
            )

        return current_user

    return dependency