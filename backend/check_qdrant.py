
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue

from app.core.config import settings


def count_vectors(client, kb_id):
    result = client.count(
        collection_name=settings.QDRANT_COLLECTION_NAME,
        count_filter=Filter(
            must=[
                FieldCondition(
                    key="knowledge_base_id",
                    match=MatchValue(value=kb_id)
                )
            ]
        ),
        exact=True
    )

    return result.count


def main():
    client = QdrantClient(
        path=str(settings.QDRANT_LOCAL_PATH)
    )

    try:
        print("========== Qdrant 检查 ==========")

        for kb_id in [1, 4]:
            count = count_vectors(client, kb_id)

            print(f"知识库 ID: {kb_id}")
            print(f"向量数量: {count}")
            print("--------------------------")

    finally:
        client.close()


if __name__ == "__main__":
    main()
