import logging
import logging
from app.security.file_validation import (
    validate_upload_file
)
logger = logging.getLogger(__name__)
from fastapi import Query
from app.models.chunk import Chunk
from app.schemas.chunk import ChunkPublic, DocumentProcessResult
from app.services.document_processor import process_document
from app.services.vector_service import vectorize_document
from fastapi import (
    APIRouter,
    Depends,
    UploadFile,
    File,
    HTTPException,
    status,
    Response
)
from app.security.rate_limit import rate_limit_user
from sqlalchemy.orm import Session

from sqlalchemy import select

from app.db.session import get_db

from app.api.deps import get_current_user

from app.models.user import User

from app.models.knowledge_base import KnowledgeBase

from app.models.document import Document

from app.schemas.document import DocumentPublic

from app.services.file_storage import (
    save_upload_file,
    delete_stored_file
)


router = APIRouter(
    tags=["文档管理"]
)

logger = logging.getLogger(__name__)


# 上传文档
@router.post(
    "/knowledge-bases/{knowledge_base_id}/documents",
    response_model=DocumentPublic,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(
            rate_limit_user(
                "upload",
                10,
                60
            )
        )
    ]

 )
async def upload_document(

    knowledge_base_id: int,

    file: UploadFile = File(...),

    db: Session = Depends(get_db),

    current_user: User = Depends(get_current_user)

):
    await validate_upload_file(file)

    # 1. 检查知识库是否存在且属于当前用户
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

    # 2. 保存文件到服务器
    file_info = await save_upload_file(
        file,
        current_user.id
    )

    # 3. 创建数据库记录
    document = Document(

        knowledge_base_id=knowledge_base.id,

        user_id=current_user.id,

        original_filename=file_info["original_filename"],

        stored_filename=file_info["stored_filename"],

        file_path=file_info["file_path"],

        file_type=file_info["file_type"],

        file_size=file_info["file_size"],

        status="uploaded"

    )

    db.add(document)

    try:

        db.commit()
        delete_points_by_document(document.id)

        db.refresh(document)

    except Exception:

        logger.exception(
            "文档向量化失败，document_id=%s",
            document_id
        )

        db.rollback()

        # 数据库写入失败时清理磁盘文件
        delete_stored_file(
            file_info["file_path"]
        )

        logger.exception("文档数据库记录保存失败")

        raise HTTPException(
            status_code=500,
            detail="文档信息保存失败"
        )

    return document


# 查询指定知识库中的文档
@router.get(
    "/knowledge-bases/{knowledge_base_id}/documents",
    response_model=list[DocumentPublic]
)
def get_documents(

    knowledge_base_id: int,

    db: Session = Depends(get_db),

    current_user: User = Depends(get_current_user)

):

    # 先验证知识库归属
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

    documents = db.scalars(
        select(Document)
        .where(
            Document.knowledge_base_id == knowledge_base_id,
            Document.user_id == current_user.id
        )
        .order_by(
            Document.created_at.desc()
        )
    ).all()

    return documents


# 查询单个文档
@router.get(
    "/documents/{document_id}",
    response_model=DocumentPublic
)
def get_document(

    document_id: int,

    db: Session = Depends(get_db),

    current_user: User = Depends(get_current_user)

):

    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id
        )
    )

    if document is None:

        raise HTTPException(
            status_code=404,
            detail="文档不存在或无权访问"
        )

    return document


# 删除文档
@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_document(

    document_id: int,

    db: Session = Depends(get_db),

    current_user: User = Depends(get_current_user)

):

    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id
        )
    )

    if document is None:

        raise HTTPException(
            status_code=404,
            detail="文档不存在或无权访问"
        )

    file_path = document.file_path

    # 删除数据库记录
    db.delete(document)

    db.commit()

    # 删除实际文件
    try:

        delete_stored_file(file_path)

    except OSError:

        logger.exception(
            "文档记录已删除，但磁盘文件删除失败：%s",
            file_path
        )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )



@router.post(
    "/documents/{document_id}/process",
    response_model=DocumentProcessResult,
)
def process_document_api(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 同时校验文档归属和知识库归属。
    document = db.scalar(
        select(Document)
        .join(
            KnowledgeBase,
            Document.knowledge_base_id == KnowledgeBase.id,
        )
        .where(
            Document.id == document_id,
            Document.user_id == current_user.id,
            KnowledgeBase.user_id == current_user.id,
        )
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="文档不存在或无权访问",
        )

    if document.status == "processing":
        raise HTTPException(
            status_code=409,
            detail="该文档正在处理中",
        )

    try:
        chunk_count = process_document(db, document)
        db.refresh(document)

        return DocumentProcessResult(
            document_id=document.id,
            status=document.status,
            chunk_count=chunk_count,
            message="文档解析、清洗和 Chunk 切分成功",
        )

    except Exception:
        # 具体错误已经写入 documents.error_message。
        logger.exception("文档处理 API 失败 document_id=%s", document_id)
        raise HTTPException(
            status_code=500,
            detail="文档处理失败，请查询文档状态和 error_message",
        )


@router.get(
    "/documents/{document_id}/chunks",
    response_model=list[ChunkPublic],
)
def get_document_chunks_api(
    document_id: int,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 先验证文档和知识库都属于当前用户。
    document = db.scalar(
        select(Document)
        .join(
            KnowledgeBase,
            Document.knowledge_base_id == KnowledgeBase.id,
        )
        .where(
            Document.id == document_id,
            Document.user_id == current_user.id,
            KnowledgeBase.user_id == current_user.id,
        )
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="文档不存在或无权访问",
        )

    chunks = db.scalars(
        select(Chunk)
        .where(
            Chunk.document_id == document_id,
            Chunk.user_id == current_user.id,
            Chunk.knowledge_base_id == document.knowledge_base_id,
        )
        .order_by(Chunk.chunk_index.asc())
        .limit(limit)
    ).all()

    return chunks


# 文档向量化
@router.post("/documents/{document_id}/vectorize")
def vectorize_document_api(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id
        )
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="文档不存在或无权访问"
        )

    try:
        result = vectorize_document(db, document)
        return {
            "message": "文档向量化成功",
            "data": result
        }
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )
    except Exception:
        db.rollback()
        document.status = "failed"
        document.error_message = "文档向量化失败"
        db.commit()

        logger.exception("文档向量化失败")
        raise HTTPException(
            status_code=500,
            detail="文档向量化失败"
        )