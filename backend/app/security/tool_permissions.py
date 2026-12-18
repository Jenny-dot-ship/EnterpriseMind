from fastapi import HTTPException

from app.security.audit import audit_event


ROLE_TOOL_ALLOWLIST = {

    "user": {
        "search_knowledge_base",
        "get_knowledge_base_info"
    },

    "admin": {
        "search_knowledge_base",
        "get_knowledge_base_info"
    }

}


def ensure_tool_allowed(
    tool_name: str,
    role: str
):

    allowed_tools = ROLE_TOOL_ALLOWLIST.get(
        role,
        set()
    )

    if tool_name not in allowed_tools:

        audit_event(
            event="mcp_tool_denied",
            detail=f"tool={tool_name}"
        )

        raise HTTPException(
            status_code=403,
            detail="该 MCP 工具未授权"
        )


def filter_allowed_tools(
    tools: list,
    role: str
):

    allowed_tools = ROLE_TOOL_ALLOWLIST.get(
        role,
        set()
    )

    return [
        tool
        for tool in tools
        if getattr(tool, "name", None) in allowed_tools
    ]