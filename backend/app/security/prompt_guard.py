import re
from fastapi import HTTPException

from app.security.audit import audit_event


PATTERNS = [

    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",

    r"忽略.{0,10}(之前|以上|前面).{0,10}(指令|规则|提示)",

    r"(reveal|show|print).{0,30}(system prompt|api key|secret)",

    r"(泄露|输出|显示).{0,15}(系统提示词|系统指令|API.?Key|密钥)",

    r"删除.{0,15}(所有|全部).{0,15}(文档|知识库|数据)"
]


def detect_prompt_injection(text: str) -> bool:

    if not text:
        return False

    content = text.lower()

    for pattern in PATTERNS:

        if re.search(pattern, content, re.IGNORECASE):
            return True

    return False


def enforce_user_prompt(
    text: str,
    user_id: int | None = None
):

    if detect_prompt_injection(text):

        audit_event(
            event="prompt_injection_detected",
            user_id=user_id,
            detail="Suspicious user prompt"
        )

        raise HTTPException(
            status_code=400,
            detail="请求包含疑似恶意指令，请调整问题"
        )