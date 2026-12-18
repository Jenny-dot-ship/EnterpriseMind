import logging

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    Response
)

from sqlalchemy.orm import Session

from sqlalchemy import select

from app.db.session import get_db

from app.api.deps import get_current_user

from app.models.user import User

from app.models.knowledge_base import KnowledgeBase

from app.models.document import Document

from app.schemas.knowledge_base import (
    KnowledgeBaseCreate,
    KnowledgeBaseUpdate,
    KnowledgeBasePublic
)

from app.services.file_storage import delete_stored_file


router = APIRouter(
    prefix="/knowledge-bases",
    tags=["知识库管理"]
)

logger = logging.getLogger(__name__)


# 创建知识库
@router.post(
    "",
    response_model=KnowledgeBasePublic,
    status_code=status.HTTP_201_CREATED
)
def create_knowledge_base(

    data: KnowledgeBaseCreate,

    db: Session = Depends(get_db),

    current_user: User = Depends(get_current_user)

):

    knowledge_base = KnowledgeBase(

        user_id=current_user.id,

        name=data.name.strip(),

        description=data.description

    )

    db.add(knowledge_base)

    db.commit()

    db.refresh(knowledge_base)

    return knowledge_base


# 获取当前用户的所有知识库
@router.get(
    "",
    response_model=list[KnowledgeBasePublic]
)
def get_knowledge_bases(

    db: Session = Depends(get_db),

    current_user: User = Depends(get_current_user)

):

    statement = (
        select(KnowledgeBase)
        .where(
            KnowledgeBase.user_id == current_user.id
        )
        .order_by(
            KnowledgeBase.created_at.desc()
        )
    )

    knowledge_bases = db.scalars(statement).all()

    return knowledge_bases


# 获取单个知识库
@router.get(
    "/{knowledge_base_id}",
    response_model=KnowledgeBasePublic
)
def get_knowledge_base(

    knowledge_base_id: int,

    db: Session = Depends(get_db),

    current_user: User = Depends(get_current_user)

):

    knowledge_base = db.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.user_id == current_user.id
        )
    )

    if knowledge_base is None:

        raise HTTPException(
            status_code=404,
            detail="知识库不存在或无权访问"
        )

    return knowledge_base


# 修改知识库
@router.patch(
    "/{knowledge_base_id}",
    response_model=KnowledgeBasePublic
)
def update_knowledge_base(

    knowledge_base_id: int,

    data: KnowledgeBaseUpdate,

    db: Session = Depends(get_db),

    current_user: User = Depends(get_current_user)

):

    knowledge_base = db.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.user_id == current_user.id
        )
    )

    if knowledge_base is None:

        raise HTTPException(
            status_code=404,
            detail="知识库不存在或无权访问"
        )

    update_data = data.model_dump(
        exclude_unset=True
    )

    if "name" in update_data and update_data["name"] is not None:

        update_data["name"] = update_data["name"].strip()

        if not update_data["name"]:

            raise HTTPException(
                status_code=422,
                detail="知识库名称不能为空"
            )

    for key, value in update_data.items():

        setattr(knowledge_base, key, value)

    db.commit()

    db.refresh(knowledge_base)

    return knowledge_base


# 删除知识库
@router.delete(
    "/{knowledge_base_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_knowledge_base(

    knowledge_base_id: int,

    db: Session = Depends(get_db),

    current_user: User = Depends(get_current_user)

):

    knowledge_base = db.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.user_id == current_user.id
        )
    )

    if knowledge_base is None:

        raise HTTPException(
            status_code=404,
            detail="知识库不存在或无权访问"
        )

    # 先记录知识库下的所有文件路径
    documents = db.scalars(
        select(Document).where(
            Document.knowledge_base_id == knowledge_base.id,
            Document.user_id == current_user.id
        )
    ).all()

    file_paths = [
        document.file_path
        for document in documents
    ]

    # 删除知识库
    # 数据库通过外键 CASCADE 删除关联文档记录
    db.delete(knowledge_base)

    db.commit()

    # 数据库删除成功后，再删除磁盘文件
    for file_path in file_paths:

        try:

            delete_stored_file(file_path)

        except OSError:

            logger.exception(
                "删除知识库文件失败: %s",
                file_path
            )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )