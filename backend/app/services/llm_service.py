
import logging
from typing import List, Dict

from openai import (
    OpenAI,
    APIError,
    APITimeoutError,
    RateLimitError,
)

from app.core.config import settings


logger = logging.getLogger(__name__)

_client = None


def get_llm_client() -> OpenAI:
    """
    获取智谱 GLM 客户端
    """

    global _client

    if _client is None:

        api_key = settings.ZHIPUAI_API_KEY

        if not api_key:
            raise RuntimeError(
                "未配置 ZHIPUAI_API_KEY"
            )

        _client = OpenAI(
            api_key=api_key,
            base_url=settings.ZHIPUAI_BASE_URL,
            timeout=60.0,
            max_retries=2,
        )

    return _client


def generate_answer(
    messages: List[Dict[str, str]],
    max_tokens: int = 1024,
) -> str:
    """
    调用智谱 GLM 生成回答

    Args:
        messages: 对话消息
        max_tokens: 最大生成 Token 数

    Returns:
        模型生成的文本
    """

    client = get_llm_client()

    try:

        response = client.chat.completions.create(
            model=settings.ZHIPUAI_MODEL,

            messages=messages,

            temperature=0.2,

            top_p=0.7,

            max_tokens=max_tokens,
        )

        answer = response.choices[0].message.content

        if not answer or not answer.strip():
            raise RuntimeError(
                "GLM 返回了空回答"
            )

        return answer.strip()

    except APITimeoutError as e:

        logger.exception("智谱 API 请求超时")

        raise RuntimeError(
            "智谱 AI 请求超时"
        ) from e

    except RateLimitError as e:

        logger.exception("智谱 API 请求频率超限")

        raise RuntimeError(
            "智谱 AI 请求频率超限或额度不足"
        ) from e

    except APIError as e:

        logger.exception("智谱 API 调用失败")

        raise RuntimeError(
            "智谱 AI 服务调用失败"
        ) from e
