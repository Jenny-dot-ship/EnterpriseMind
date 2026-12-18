
import asyncio
import json

from mcp import Client

from app.core.config import settings


# 使用已有测试数据
USER_ID = 1
KNOWLEDGE_BASE_ID = 1


async def main():

    print("========== MCP Client 测试 ==========")

    async with Client(settings.MCP_SERVER_URL) as client:

        # 1. 发现工具
        print("\n========== 工具发现 ==========")

        tools = await client.list_tools()

        for item in tools.tools:
            print(
                f"工具名称：{item.name}"
            )
            print(
                f"工具说明：{item.description}"
            )

        # 2. 读取 Resource
        print("\n========== Resource 测试 ==========")

        resource = await client.read_resource(
            "enterprise://mcp/capabilities"
        )

        for item in resource.contents:
            if hasattr(item, "text"):
                print(item.text)

        # 3. 获取知识库信息
        print("\n========== 知识库信息测试 ==========")

        info = await client.call_tool(
            "get_knowledge_base_info",
            {
                "knowledge_base_id": KNOWLEDGE_BASE_ID,
                "user_id": USER_ID
            }
        )

        if info.is_error:
            raise RuntimeError(str(info.content))

        print(
            json.dumps(
                info.structured_content,
                ensure_ascii=False,
                indent=2
            )
        )

        # 4. 搜索知识库
        print("\n========== 知识库搜索测试 ==========")

        result = await client.call_tool(
            "search_knowledge_base",
            {
                "query": "公司的年假制度是什么？",
                "knowledge_base_id": KNOWLEDGE_BASE_ID,
                "user_id": USER_ID,
                "top_k": 5
            }
        )

        if result.is_error:
            raise RuntimeError(str(result.content))

        print(
            json.dumps(
                result.structured_content,
                ensure_ascii=False,
                indent=2
            )
        )

    print("\nMCP Client 测试成功！")


if __name__ == "__main__":
    asyncio.run(main())
