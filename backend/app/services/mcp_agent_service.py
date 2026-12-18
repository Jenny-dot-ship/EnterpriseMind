import json
from typing import Any

from langchain.mcp import MCPAdapter
from app.security.tool_permissions import (
    filter_allowed_tools,
    ensure_tool_allowed
)

from langchain_openai import ChatOpenAI
from langchain_core.messages import (
    SystemMessage,
    HumanMessage,
    AIMessage,
    ToolMessage
)
from langchain_core.tools import StructuredTool
from langgraph.graph import (
    StateGraph,
    MessagesState,
    START,
    END
)
from langgraph.prebuilt import (
    ToolNode,
    tools_condition
)
from langgraph.checkpoint.memory import InMemorySaver
from app.core.config import settings


# =====================================================
# Checkpoint
# =====================================================
# 当前开发阶段使用内存 Checkpoint。
# 真正持久化的用户聊天记录仍然保存在 MySQL。
_checkpointer = InMemorySaver()

SYSTEM_PROMPT = """
你是 EnterpriseMind 企业智能知识库 Agent。

你可以使用以下 MCP 工具：

1. search_knowledge_base
   搜索用户当前知识库中的文档内容。

2. get_knowledge_base_info
   获取当前知识库的信息。

工作要求：

1. 当用户询问知识库中的制度、规定、资料时，
   优先调用 search_knowledge_base。

2. 不能编造知识库中不存在的信息。

3. 必须根据工具返回的内容组织答案。

4. 如果没有检索到相关资料，明确告诉用户。

5. 使用中文回答。

6. 不要要求用户提供 user_id 或 knowledge_base_id，
   这些信息由系统自动注入。
"""


# =====================================================
# MCP 工具返回结果转换
# =====================================================
def normalize_tool_output(result: Any) -> str:
    # MCPAdapter 的工具可能返回 content 和 artifact
    if isinstance(result, tuple) and len(result) == 2:
        content, artifact = result
        result = artifact if artifact is not None else content
    if isinstance(result, str):
        return result
    if hasattr(result, "model_dump"):
        result = result.model_dump()
    return json.dumps(
        result,
        ensure_ascii=False,
        default=str
    )


# =====================================================
# MCP 工具包装
# 将 user_id、knowledge_base_id 隐藏在模型参数之外
# 增加工具执行前权限校验 ensure_tool_allowed
# =====================================================
def build_agent_tools(
    mcp_tools,
    user_id: int,
    knowledge_base_id: int,
    user_role: str
):
    tool_map = {
        item.name: item
        for item in mcp_tools
    }

    required_tools = {
        "search_knowledge_base",
        "get_knowledge_base_info"
    }
    missing = required_tools - set(tool_map)
    if missing:
        raise RuntimeError(
            f"MCP Server 缺少工具：{missing}"
        )

    raw_search = tool_map["search_knowledge_base"]
    raw_info = tool_map["get_knowledge_base_info"]

    # ---------------------------------------------
    # Agent 可见的搜索工具
    # ---------------------------------------------
    async def search_knowledge_base(
        query: str,
        top_k: int = 5
    ) -> str:
        """
        搜索当前用户当前知识库的文档内容。
        """
        # 文档第二步：真正调用工具前校验权限
        ensure_tool_allowed("search_knowledge_base", user_role)

        result = await raw_search.ainvoke({
            "query": query,
            "top_k": top_k,
            # 由 Host 注入，不由模型决定
            "user_id": user_id,
            "knowledge_base_id": knowledge_base_id
        })
        return normalize_tool_output(result)

    search_tool = StructuredTool.from_function(
        coroutine=search_knowledge_base,
        name="search_knowledge_base",
        description=raw_search.description
    )

    # ---------------------------------------------
    # Agent 可见的知识库信息工具
    # ---------------------------------------------
    async def get_knowledge_base_info() -> str:
        """
        获取当前知识库信息。
        """
        # 文档第二步：真正调用工具前校验权限
        ensure_tool_allowed("get_knowledge_base_info", user_role)

        result = await raw_info.ainvoke({
            "user_id": user_id,
            "knowledge_base_id": knowledge_base_id
        })
        return normalize_tool_output(result)

    info_tool = StructuredTool.from_function(
        coroutine=get_knowledge_base_info,
        name="get_knowledge_base_info",
        description=raw_info.description
    )

    return [
        search_tool,
        info_tool
    ]


# =====================================================
# LangGraph Agent 构建
# =====================================================
def build_agent_graph(tools):
    # 智谱 GLM 使用 OpenAI 兼容接口
    llm = ChatOpenAI(
        model=settings.ZHIPUAI_MODEL,
        api_key=settings.ZHIPUAI_API_KEY,
        base_url=settings.ZHIPUAI_BASE_URL,
        temperature=0.2,
        timeout=60,
        max_retries=2
    )

    # 绑定工具
    llm_with_tools = llm.bind_tools(tools)

    # ---------------------------------------------
    # Agent 节点
    # ---------------------------------------------
    async def agent_node(state: MessagesState):
        response = await llm_with_tools.ainvoke(
            state["messages"]
        )
        return {
            "messages": [response]
        }

    # ---------------------------------------------
    # 创建工作流
    # ---------------------------------------------
    builder = StateGraph(MessagesState)
    builder.add_node(
        "agent",
        agent_node
    )
    builder.add_node(
        "tools",
        ToolNode(tools)
    )

    # 起点 -> Agent
    builder.add_edge(
        START,
        "agent"
    )

    # Agent 根据模型输出决定是否调用工具
    builder.add_conditional_edges(
        "agent",
        tools_condition,
        {
            "tools": "tools",
            "__end__": END
        }
    )

    # 工具执行结束后重新回到 Agent
    builder.add_edge(
        "tools",
        "agent"
    )

    return builder.compile(
        checkpointer=_checkpointer
    )


# =====================================================
# 历史消息转换
# =====================================================
def convert_history(history: list[dict]):
    messages = []
    for item in history:
        role = item.get("role")
        content = item.get("content", "")
        if role == "user":
            messages.append(
                HumanMessage(content=content)
            )
        elif role == "assistant":
            messages.append(
                AIMessage(content=content)
            )
    return messages


# =====================================================
# 提取工具返回的检索来源
# =====================================================
def extract_sources(messages):
    sources = []
    for message in messages:
        if not isinstance(message, ToolMessage):
            continue
        if message.name != "search_knowledge_base":
            continue

        content = message.content
        if isinstance(content, list):
            content = "".join(
                block.get("text", "")
                for block in content
                if isinstance(block, dict)
            )
        if not isinstance(content, str):
            continue

        try:
            data = json.loads(content)
        except (ValueError, TypeError):
            continue
        if not isinstance(data, dict):
            continue

        results = data.get("results", [])
        for item in results:
            if not isinstance(item, dict):
                continue
            metadata = item.get("metadata") or {}
            sources.append({
                "citation": f"[{len(sources) + 1}]",
                "document_id": item.get(
                    "document_id",
                    metadata.get("document_id")
                ),
                "chunk_id": item.get(
                    "chunk_id",
                    metadata.get("chunk_id")
                ),
                "chunk_index": item.get(
                    "chunk_index",
                    metadata.get("chunk_index")
                ),
                "content": (
                    item.get("content")
                    or item.get("text")
                    or metadata.get("content")
                    or metadata.get("text")
                    or ""
                ),
                "source_location": (
                    item.get("source_location")
                    or metadata.get("source_location")
                    or {}
                )
            })
    return sources


# =====================================================
# 执行 MCP Agent
# =====================================================
async def run_mcp_agent(
    question: str,
    user_id: int,
    knowledge_base_id: int,
    conversation_id: int,
    user_role: str,
    history: list[dict] | None = None
):
    history = history or []
    # 一个用户的一个会话对应一个独立线程
    thread_id = (
        f"user:{user_id}:conversation:{conversation_id}"
    )
    config = {
        "configurable": {
            "thread_id": thread_id
        },
        "recursion_limit": 12
    }

    async with MCPAdapter(
        settings.MCP_SERVER_URL
    ) as adapter:
        # 动态发现工具
        discovered_tools = await adapter.list_tools()
        print(
            "发现 MCP 工具：",
            [item.name for item in discovered_tools]
        )

        raw_built_tools = build_agent_tools(
            discovered_tools,
            user_id,
            knowledge_base_id,
            user_role
        )

        # 文档第一步：传给 Agent 之前过滤工具列表
        tools = filter_allowed_tools(
            raw_built_tools,
            user_role
        )

        # 创建 LangGraph
        graph = build_agent_graph(tools)

        snapshot = await graph.aget_state(config)
        previous_messages = (
            snapshot.values.get("messages", [])
            if snapshot.values
            else []
        )

        if previous_messages:
            # 已有 Checkpoint，只添加本轮问题
            input_messages = [
                HumanMessage(content=question)
            ]
            old_message_count = len(previous_messages)
        else:
            # 新会话或服务重启后，从 MySQL 恢复历史
            input_messages = [
                SystemMessage(content=SYSTEM_PROMPT),
                *convert_history(history),
                HumanMessage(content=question)
            ]
            old_message_count = len(input_messages)

        # 执行 Agent 工作流
        result = await graph.ainvoke(
            {
                "messages": input_messages
            },
            config=config
        )

        # 只分析本轮新增消息
        new_messages = result["messages"][old_message_count:]

        # 获取最终回答
        answer = ""
        for message in reversed(new_messages):
            if isinstance(message, AIMessage) and message.content:
                answer = message.content
                if isinstance(answer, list):
                    answer = "".join(
                        item.get("text", "")
                        for item in answer
                        if isinstance(item, dict)
                    )
                break
        if not answer:
            raise RuntimeError("Agent 没有生成最终回答")

        # 获取本轮工具调用记录
        tool_calls = []
        for message in new_messages:
            if isinstance(message, AIMessage):
                for call in message.tool_calls:
                    tool_calls.append({
                        "name": call["name"],
                        "arguments": call["args"]
                    })

        # 提取检索引用
        sources = extract_sources(new_messages)

        return {
            "answer": answer,
            "sources": sources,
            "source_count": len(sources),
            "tool_calls": tool_calls
        }
