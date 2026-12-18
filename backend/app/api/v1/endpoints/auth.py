from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status
)
from fastapi import Depends

from app.security.rate_limit import (
    rate_limit_ip
)
from sqlalchemy.orm import Session

from sqlalchemy import select, or_

from sqlalchemy.exc import IntegrityError

from app.db.session import get_db

from app.models.user import User

from app.schemas.user import (
    UserRegister,
    UserLogin,
    UserPublic,
    Token
)

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token
)


router = APIRouter(
    prefix="/auth",
    tags=["用户认证"]
)


# 用户注册
@router.post(
    "/register",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED
)
def register(
    user_data: UserRegister,
    db: Session = Depends(get_db)
):

    # 检查用户名和邮箱是否重复
    existing_user = db.scalar(
        select(User).where(
            or_(
                User.username == user_data.username,
                User.email == str(user_data.email)
            )
        )
    )

    if existing_user:

        raise HTTPException(
            status_code=409,
            detail="用户名或邮箱已经存在"
        )

    # 创建用户
    user = User(
        username=user_data.username,
        email=str(user_data.email),
        password_hash=hash_password(
            user_data.password
        )
    )

    db.add(user)

    try:

        db.commit()

        db.refresh(user)

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="用户名或邮箱已经存在"
        )

    return user


# 用户登录
@router.post(
    "/login",
    dependencies=[
        Depends(
            rate_limit_ip(
                "login",
                5,
                60
            )
        )
    ],
    response_model=Token
)
def login(
    login_data: UserLogin,
    db: Session = Depends(get_db)
):

    # 根据邮箱查询用户
    user = db.scalar(
        select(User).where(
            User.email == str(login_data.email)
        )
    )

    # 验证密码
    if (
        user is None
        or not verify_password(
            login_data.password,
            user.password_hash
        )
    ):

        raise HTTPException(
            status_code=401,
            detail="邮箱或密码错误"
        )

    if not user.is_active:

        raise HTTPException(
            status_code=403,
            detail="账号已被禁用"
        )

    # 创建 Token
    access_token = create_access_token(
        subject=str(user.id)
    )

    return Token(
        access_token=access_token,
        token_type="bearer"
    )