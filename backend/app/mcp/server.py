
import json
from typing import Any

from sqlalchemy import select

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from app.db.session import get_db
from app.models.knowledge_base import KnowledgeBase
from app.services.retrieval_service import hybrid_search


mcp = MCPServer(
    "EnterpriseMind MCP Server",
    instructions="""
    EnterpriseMind 企业知识库 MCP 服务。

    提供以下能力：
    1. 查询知识库信息
    2. 搜索知识库内容
    3. 返回检索结果及来源信息

    所有工具仅提供只读查询能力。
    """
)


def open_db():
    """
    获取数据库 Session。
    复用项目已有的 get_db。
    """
    generator = get_db()
    db = next(generator)
    return db, generator


def json_safe(data: Any):
    """
    将查询结果转换为 JSON 可序列化对象。
    """
    return json.loads(
        json.dumps(
            data,
            ensure_ascii=False,
            default=str
        )
    )


def check_knowledge_base(db, user_id: int, knowledge_base_id: int):

    kb = db.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.user_id == user_id
        )
    )

    if kb is None:
        raise ValueError("知识库不存在或无权访问")

    return kb


# =====================================================
# Tool 1：获取知识库信息
# =====================================================

@mcp.tool(
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False
    )
)
def get_knowledge_base_info(
    knowledge_base_id: int,
    user_id: int
) -> dict[str, Any]:
    """
    获取指定用户拥有的知识库信息。

    Args:
        knowledge_base_id: 知识库 ID
        user_id: 当前登录用户 ID
    """

    db, generator = open_db()

    try:

        kb = check_knowledge_base(
            db,
            user_id,
            knowledge_base_id
        )

        return {
            "knowledge_base_id": kb.id,
            "name": kb.name,
            "description": kb.description,
            "user_id": kb.user_id
        }

    finally:
        generator.close()


# =====================================================
# Tool 2：搜索知识库
# =====================================================

@mcp.tool(
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False
    )
)
def search_knowledge_base(
    query: str,
    knowledge_base_id: int,
    user_id: int,
    top_k: int = 5
) -> dict[str, Any]:
    """
    在指定知识库中进行混合检索。

    Args:
        query: 用户的问题
        knowledge_base_id: 知识库 ID
        user_id: 当前登录用户 ID
        top_k: 返回结果数量
    """

    if not query.strip():
        raise ValueError("搜索问题不能为空")

    if top_k < 1 or top_k > 10:
        raise ValueError("top_k 必须在 1 到 10 之间")

    db, generator = open_db()

    try:

        # 先验证用户是否拥有该知识库
        check_knowledge_base(
            db,
            user_id,
            knowledge_base_id
        )

        # 复用 Day 6 已经完成的混合检索
        result = hybrid_search(
            db=db,
            query=query.strip(),
            user_id=user_id,
            knowledge_base_id=knowledge_base_id,
            top_k=top_k
        )

        return json_safe(result)

    finally:
        generator.close()


# =====================================================
# Resource：提供 MCP 服务能力说明
# =====================================================

@mcp.resource("enterprise://mcp/capabilities")
def get_capabilities() -> str:
    """
    获取 EnterpriseMind MCP 服务能力说明。
    """

    return json.dumps(
        {
            "service": "EnterpriseMind MCP",
            "version": "1.0",
            "tools": [
                "get_knowledge_base_info",
                "search_knowledge_base"
            ],
            "resources": [
                "enterprise://mcp/capabilities"
            ]
        },
        ensure_ascii=False,
        indent=2
    )


# =====================================================
# 启动 MCP Server
# =====================================================

if __name__ == "__main__":

    print("EnterpriseMind MCP Server starting...")

    mcp.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8010,
        streamable_http_path="/mcp"
    )
