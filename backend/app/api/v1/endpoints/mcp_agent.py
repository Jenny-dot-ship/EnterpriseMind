
from datetime import datetime

from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)
from fastapi import Depends
from app.security.rate_limit import rate_limit_user

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db

from app.api.deps import get_current_user

from app.models.user import User
from app.models.knowledge_base import KnowledgeBase
from app.models.conversation import Conversation
from app.models.message import Message

from app.schemas.mcp_agent import (
    MCPAgentChatRequest,
    MCPAgentChatResponse
)

from app.services.mcp_agent_service import run_mcp_agent


router = APIRouter(
    prefix="/mcp-agent",
    tags=["MCP Agent"]
)


@router.post(
    "/chat",
    response_model=MCPAgentChatResponse,
    dependencies=[
        Depends(
            rate_limit_user(
                "agent_ask",
                20,
                60
            )
        )
    ]

)

async def mcp_agent_chat(

    data: MCPAgentChatRequest,

    db: Session = Depends(get_db),

    current_user: User = Depends(get_current_user)

):

    # ==========================================
    # 1. 检查知识库权限
    # ==========================================

    kb = db.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == data.knowledge_base_id,
            KnowledgeBase.user_id == current_user.id
        )
    )

    if kb is None:

        raise HTTPException(
            status_code=404,
            detail="知识库不存在或无权访问"
        )

    # ==========================================
    # 2. 获取或创建会话
    # ==========================================

    if data.conversation_id is not None:

        conversation = db.scalar(
            select(Conversation).where(
                Conversation.id == data.conversation_id,
                Conversation.user_id == current_user.id
            )
        )

        if conversation is None:

            raise HTTPException(
                status_code=404,
                detail="会话不存在或无权访问"
            )

        if conversation.knowledge_base_id not in (
            None,
            data.knowledge_base_id
        ):

            raise HTTPException(
                status_code=400,
                detail="会话所属知识库不匹配"
            )

        if conversation.knowledge_base_id is None:
            conversation.knowledge_base_id = data.knowledge_base_id

    else:

        conversation = Conversation(

            user_id=current_user.id,

            knowledge_base_id=data.knowledge_base_id,

            title=data.query[:80]

        )

        db.add(conversation)

        db.flush()

    # ==========================================
    # 3. 获取 MySQL 历史消息
    # ==========================================

    history_rows = db.scalars(

        select(Message)
        .where(
            Message.conversation_id == conversation.id
        )
        .order_by(Message.id.desc())
        .limit(10)

    ).all()

    history = [

        {
            "role": item.role,
            "content": item.content
        }

        for item in reversed(history_rows)

    ]

    # ==========================================
    # 4. 调用 MCP + LangGraph Agent
    # ==========================================

    try:

        result = await run_mcp_agent(

            question=data.query,

            user_id=current_user.id,

            knowledge_base_id=data.knowledge_base_id,

            conversation_id=conversation.id,

            history=history

        )

    except Exception as e:

        db.rollback()

        raise HTTPException(
            status_code=502,
            detail=f"MCP Agent 调用失败：{str(e)}"
        ) from e

    # ==========================================
    # 5. 保存用户消息
    # ==========================================

    user_message = Message(

        conversation_id=conversation.id,

        role="user",

        content=data.query

    )

    db.add(user_message)

    # ==========================================
    # 6. 保存 Agent 回答
    # ==========================================

    assistant_message = Message(

        conversation_id=conversation.id,

        role="assistant",

        content=result["answer"],

        citations=result["sources"]

    )

    db.add(assistant_message)

    # 更新时间
    conversation.updated_at = datetime.now()

    db.commit()

    db.refresh(assistant_message)

    # ==========================================
    # 7. 返回结果
    # ==========================================

    return {

        "conversation_id": conversation.id,

        "answer": result["answer"],

        "sources": result["sources"],

        "source_count": result["source_count"],

        "tool_calls": result["tool_calls"]

    }
