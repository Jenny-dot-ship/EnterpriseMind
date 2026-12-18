import logging
from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)
from app.security.rate_limit import rate_limit_user
from app.security.prompt_guard import enforce_user_prompt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.knowledge_base import KnowledgeBase

from app.schemas.retrieval import (
    RetrievalRequest,
    RetrievalResponse
)
# 新增：RAG 请求响应结构
from app.schemas.rag import (
    RAGAskRequest,
    RAGAskResponse
)

from app.services.retrieval_service import hybrid_search
from app.services.rag_service import generate_rag_answer

router = APIRouter(
    prefix="/retrieval",
    tags=["混合检索"]
)

logger = logging.getLogger(__name__)


@router.post(
    "/search",
    response_model=RetrievalResponse
)
def search_knowledge_base(
    data: RetrievalRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    Depends(
        rate_limit_user(
            "retrieval_search",
            30,
            60
        )
    ),
    enforce_user_prompt(
        data.query,
        current_user.id
    )

    # 1. 验证知识库是否属于当前用户
    knowledge_base = db.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == data.knowledge_base_id,
            KnowledgeBase.user_id == current_user.id
        )
    )
    if knowledge_base is None:
        raise HTTPException(
            status_code=404,
            detail="知识库不存在或无权访问"
        )
    # 2. 执行混合检索
    try:
        result = hybrid_search(
            db=db,
            query=data.query,
            user_id=current_user.id,
            knowledge_base_id=data.knowledge_base_id,
            top_k=data.top_k
        )
        return result
    except Exception as e:
        logger.exception("知识库混合检索失败")
        raise HTTPException(
            status_code=500,
            detail="知识库检索失败，请检查后端日志"
        ) from e



@router.post(
    "/ask",
    response_model=RAGAskResponse
)
def ask_knowledge_base(
    data: RAGAskRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    dependencies = [
        Depends(
            rate_limit_user(
                "retrieval_ask",
                30,
                60
            )
        )
    ],
    enforce_user_prompt(
        data.query,
        current_user.id
    )
    """
    企业知识库 RAG 问答接口
    """

    # 1. 验证知识库归属
    knowledge_base = db.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == data.knowledge_base_id,
            KnowledgeBase.user_id == current_user.id
        )
    )

    if knowledge_base is None:
        raise HTTPException(
            status_code=404,
            detail="知识库不存在或无权访问"
        )

    try:

        # 2. 执行混合检索
        search_result = hybrid_search(
            db=db,
            query=data.query,
            user_id=current_user.id,
            knowledge_base_id=data.knowledge_base_id,
            top_k=data.top_k
        )

        # 3. 获取实际检索结果
        retrieved_chunks = search_result.get(
            "results",
            []
        )

        # 4. 调用 RAG 服务
        result = generate_rag_answer(
            question=data.query,
            retrieved_chunks=retrieved_chunks
        )

        # 5. 返回答案和引用
        return result

    except Exception as e:

        logger.exception(
            "RAG 问答执行失败"
        )

        raise HTTPException(
            status_code=500,
            detail="RAG 问答失败，请检查后端日志"
        ) from e
