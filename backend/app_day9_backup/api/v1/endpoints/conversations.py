
import logging

from datetime import datetime

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    Response
)

from sqlalchemy import select

from sqlalchemy.orm import Session

from app.db.session import get_db

from app.api.deps import get_current_user

from app.models.user import User

from app.models.knowledge_base import KnowledgeBase

from app.models.conversation import Conversation

from app.models.message import Message

from app.schemas.conversation import (
    ConversationCreate,
    ConversationPublic,
    MessagePublic,
    ConversationChatRequest,
    ConversationChatResponse
)

from app.services.retrieval_service import hybrid_search

from app.services.conversation_service import (
    generate_conversation_answer
)


router = APIRouter(
    prefix="/conversations",
    tags=["对话管理"]
)

logger = logging.getLogger(__name__)


def get_owned_conversation(
    db: Session,
    conversation_id: int,
    user_id: int
):

    conversation = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id
        )
    )

    if conversation is None:

        raise HTTPException(
            status_code=404,
            detail="会话不存在或无权访问"
        )

    return conversation


# =====================================================
# 1. 创建会话
# =====================================================

@router.post(
    "",
    response_model=ConversationPublic,
    status_code=status.HTTP_201_CREATED
)
def create_conversation(
    data: ConversationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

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

    title = (
        data.title.strip()
        if data.title and data.title.strip()
        else "新对话"
    )

    conversation = Conversation(

        user_id=current_user.id,

        knowledge_base_id=data.knowledge_base_id,

        title=title

    )

    db.add(conversation)

    db.commit()

    db.refresh(conversation)

    return conversation


# =====================================================
# 2. 获取当前用户的会话列表
# =====================================================

@router.get(
    "",
    response_model=list[ConversationPublic]
)
def get_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    conversations = db.scalars(
        select(Conversation)
        .where(
            Conversation.user_id == current_user.id
        )
        .order_by(
            Conversation.updated_at.desc()
        )
    ).all()

    return conversations


# =====================================================
# 3. 获取会话历史消息
# =====================================================

@router.get(
    "/{conversation_id}/messages",
    response_model=list[MessagePublic]
)
def get_conversation_messages(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    conversation = get_owned_conversation(
        db,
        conversation_id,
        current_user.id
    )

    messages = db.scalars(
        select(Message)
        .where(
            Message.conversation_id == conversation.id
        )
        .order_by(
            Message.created_at.asc(),
            Message.id.asc()
        )
    ).all()

    return messages


# =====================================================
# 4. 多轮对话问答
# =====================================================

@router.post(
    "/{conversation_id}/messages",
    response_model=ConversationChatResponse
)
def send_message(
    conversation_id: int,
    data: ConversationChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # 1. 检查会话归属
    conversation = get_owned_conversation(
        db,
        conversation_id,
        current_user.id
    )

    # 2. 检查知识库绑定
    if conversation.knowledge_base_id is None:

        raise HTTPException(
            status_code=400,
            detail="该会话尚未绑定知识库"
        )

    # 3. 检查知识库权限
    knowledge_base = db.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == conversation.knowledge_base_id,
            KnowledgeBase.user_id == current_user.id
        )
    )

    if knowledge_base is None:

        raise HTTPException(
            status_code=404,
            detail="知识库不存在或无权访问"
        )

    # 4. 读取最近10条历史消息
    history = db.scalars(
        select(Message)
        .where(
            Message.conversation_id == conversation.id
        )
        .order_by(
            Message.created_at.desc(),
            Message.id.desc()
        )
        .limit(10)
    ).all()

    # 恢复为时间正序
    history = list(reversed(history))

    # 5. 保存用户当前问题
    user_message = Message(

        conversation_id=conversation.id,

        role="user",

        content=data.query

    )

    db.add(user_message)

    db.commit()

    db.refresh(user_message)

    try:

        # 6. 调用 Day 6 混合检索
        search_result = hybrid_search(

            db=db,

            query=data.query,

            user_id=current_user.id,

            knowledge_base_id=conversation.knowledge_base_id,

            top_k=data.top_k

        )

        retrieved_chunks = search_result.get(
            "results",
            []
        )

        # 7. 多轮 RAG 生成
        result = generate_conversation_answer(

            question=data.query,

            history=history,

            retrieved_chunks=retrieved_chunks

        )

        # 8. 保存 AI 回答
        assistant_message = Message(

            conversation_id=conversation.id,

            role="assistant",

            content=result["answer"],

            citations=result["sources"]

        )

        db.add(assistant_message)

        # 9. 更新会话时间
        conversation.updated_at = datetime.now()

        # 第一次提问时自动生成会话标题
        if conversation.title == "新对话":

            conversation.title = data.query[:50]

        db.commit()

        db.refresh(assistant_message)

        return {

            "conversation_id": conversation.id,

            "user_message_id": user_message.id,

            "assistant_message_id": assistant_message.id,

            "answer": result["answer"],

            "sources": result["sources"],

            "source_count": result["source_count"]

        }

    except Exception as e:

        db.rollback()

        logger.exception(
            "多轮 RAG 问答失败"
        )

        raise HTTPException(
            status_code=500,
            detail="多轮问答失败，请检查后端日志"
        ) from e


# =====================================================
# 5. 删除会话
# =====================================================

@router.delete(
    "/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    conversation = get_owned_conversation(
        db,
        conversation_id,
        current_user.id
    )

    db.delete(conversation)

    db.commit()

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
