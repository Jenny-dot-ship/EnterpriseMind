
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv


# 读取 backend/.env
BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")


class EmbeddingServiceError(RuntimeError):
    pass


def _get_config():

    api_key = os.getenv("ZHIPUAI_API_KEY", "").strip()

    if not api_key:
        raise EmbeddingServiceError(
            "未配置 ZHIPU_API_KEY"
        )

    return {
        "api_key": api_key,
        "model": os.getenv(
            "ZHIPU_EMBEDDING_MODEL",
            "embedding-3"
        ),
        "dimension": int(os.getenv(
            "ZHIPU_EMBEDDING_DIMENSION",
            "1024"
        )),
        "batch_size": int(os.getenv(
            "EMBEDDING_BATCH_SIZE",
            "32"
        )),
        "url": os.getenv(
            "ZHIPU_EMBEDDING_BASE_URL",
            "https://open.bigmodel.cn/api/paas/v4/embeddings"
        )
    }


def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    将多条文本转换为向量。
    返回顺序与输入文本顺序一致。
    """

    if not texts:
        return []

    texts = [str(text).strip() for text in texts]

    if any(not text for text in texts):
        raise ValueError("不能对空文本进行向量化")

    config = _get_config()

    batch_size = config["batch_size"]
    dimension = config["dimension"]

    if not 1 <= batch_size <= 64:
        raise ValueError("batch_size 必须在 1 到 64 之间")

    if dimension not in (256, 512, 1024, 2048):
        raise ValueError("Embedding 维度配置不正确")

    all_vectors = []

    with httpx.Client(
        timeout=httpx.Timeout(90.0, connect=15.0)
    ) as client:

        for start in range(0, len(texts), batch_size):

            batch = texts[start:start + batch_size]

            response = client.post(
                config["url"],
                headers={
                    "Authorization": (
                        f"Bearer {config['api_key']}"
                    ),
                    "Content-Type": "application/json"
                },
                json={
                    "model": config["model"],
                    "input": batch,
                    "dimensions": dimension
                }
            )

            if response.is_error:
                raise EmbeddingServiceError(
                    f"Embedding API 错误："
                    f"{response.status_code} "
                    f"{response.text[:1000]}"
                )

            result = response.json()

            data = sorted(
                result["data"],
                key=lambda item: item.get("index", 0)
            )

            vectors = [
                item["embedding"]
                for item in data
            ]

            if len(vectors) != len(batch):
                raise EmbeddingServiceError(
                    "返回向量数量与输入文本数量不一致"
                )

            for vector in vectors:

                if len(vector) != dimension:
                    raise EmbeddingServiceError(
                        f"向量维度错误："
                        f"期望 {dimension}，"
                        f"实际 {len(vector)}"
                    )

                all_vectors.append([
                    float(value) for value in vector
                ])

    return all_vectors


def embed_query(query: str) -> list[float]:
    """
    将用户的问题转换成向量。
    """

    vectors = embed_texts([query])

    return vectors[0]
