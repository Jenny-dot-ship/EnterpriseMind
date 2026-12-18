
from pathlib import Path
from threading import Lock

from qdrant_client import QdrantClient, models


# EnterpriseMind 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# 正式数据库存储位置
STORAGE_PATH = PROJECT_ROOT / "data" / "qdrant_storage"

# 集合名称
COLLECTION_NAME = "enterprise_mind_chunks"

# BGE-M3 向量维度
VECTOR_SIZE = 1024

_client = None
_client_lock = Lock()


def get_qdrant_client():
    """
    获取本地 Qdrant 客户端。
    整个 FastAPI 进程共享一个客户端。
    """
    global _client

    if _client is None:
        with _client_lock:
            if _client is None:

                STORAGE_PATH.mkdir(
                    parents=True,
                    exist_ok=True
                )

                client = QdrantClient(
                    path=str(STORAGE_PATH)
                )

                # 创建集合
                if not client.collection_exists(
                    COLLECTION_NAME
                ):
                    client.create_collection(
                        collection_name=COLLECTION_NAME,
                        vectors_config=models.VectorParams(
                            size=VECTOR_SIZE,
                            distance=models.Distance.COSINE
                        )
                    )

                    print("Qdrant 集合创建成功")

                else:
                    # 检查已有集合的向量维度
                    info = client.get_collection(
                        COLLECTION_NAME
                    )

                    existing_size = (
                        info.config.params.vectors.size
                    )

                    if existing_size != VECTOR_SIZE:
                        client.close()

                        raise ValueError(
                            f"向量维度不匹配："
                            f"现有 {existing_size}，"
                            f"要求 {VECTOR_SIZE}"
                        )

                _client = client

    return _client


def close_qdrant_client():
    """
    关闭本地数据库客户端。
    """
    global _client

    if _client is not None:
        _client.close()
        _client = None


def get_collection_info():
    """
    查看集合信息。
    """
    client = get_qdrant_client()

    return client.get_collection(
        COLLECTION_NAME
    )


if __name__ == "__main__":

    client = get_qdrant_client()

    info = get_collection_info()

    print("========== Qdrant 信息 ==========")
    print("数据库路径：", STORAGE_PATH)
    print("集合名称：", COLLECTION_NAME)
    print("向量数量：", info.points_count)
    print("向量维度：", VECTOR_SIZE)

    close_qdrant_client()
