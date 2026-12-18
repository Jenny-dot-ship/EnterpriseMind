from pathlib import Path
from typing import List, Dict, Any
from qdrant_client.models import (
    Filter,
    FilterSelector,
    FieldCondition,
    MatchValue
)
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

from app.core.config import settings

_client = None


def get_qdrant_client() -> QdrantClient:
    global _client
    if _client is None:
        storage_path = Path(settings.QDRANT_LOCAL_PATH)
        storage_path.mkdir(parents=True, exist_ok=True)

        _client = QdrantClient(path=str(storage_path))
    return _client


def ensure_collection_exists():
    client = get_qdrant_client()
    collection_name = settings.QDRANT_COLLECTION_NAME

    collections = client.get_collections().collections
    collection_names = [c.name for c in collections]

    if collection_name not in collection_names:
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(
                size=1024,
                distance=Distance.COSINE
            )
        )
        print(f"已创建集合: {collection_name}")
    else:
        print(f"集合已存在: {collection_name}")


def upsert_points(points: List[PointStruct]):
    if not points:
        return

    client = get_qdrant_client()
    ensure_collection_exists()

    client.upsert(
        collection_name=settings.QDRANT_COLLECTION_NAME,
        points=points
    )


def search_points(query_vector: List[float], limit: int = 5):
    client = get_qdrant_client()
    ensure_collection_exists()

    return client.search(
        collection_name=settings.QDRANT_COLLECTION_NAME,
        query_vector=query_vector,
        limit=limit
    )


def search_points_filtered(
    query_vector: List[float],
    user_id: int,
    knowledge_base_id: int,
    limit: int = 20
):
    client = get_qdrant_client()
    ensure_collection_exists()

    result = client.query_points(
        collection_name=settings.QDRANT_COLLECTION_NAME,
        query=query_vector,
        query_filter=Filter(
            must=[
                FieldCondition(
                    key="user_id",
                    match=MatchValue(value=int(user_id))
                ),
                FieldCondition(
                    key="knowledge_base_id",
                    match=MatchValue(value=int(knowledge_base_id))
                )
            ]
        ),
        limit=limit,
        with_payload=True
    )

    return result.points



def delete_points_by_document(document_id: int):
    client = get_qdrant_client()
    ensure_collection_exists()

    client.delete(
        collection_name=settings.QDRANT_COLLECTION_NAME,
        points_selector=FilterSelector(
            filter=Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=int(document_id))
                    )
                ]
            )
        )
    )


def delete_points_by_knowledge_base(
    knowledge_base_id: int,
    user_id: int
):
    """
    删除指定用户、指定知识库下的所有向量。
    """

    client = get_qdrant_client()
    ensure_collection_exists()

    client.delete(
        collection_name=settings.QDRANT_COLLECTION_NAME,
        points_selector=FilterSelector(
            filter=Filter(
                must=[
                    FieldCondition(
                        key="knowledge_base_id",
                        match=MatchValue(
                            value=int(knowledge_base_id)
                        )
                    ),
                    FieldCondition(
                        key="user_id",
                        match=MatchValue(
                            value=int(user_id)
                        )
                    )
                ]
            )
        )
    )

    print(
        f"已删除知识库 {knowledge_base_id} "
        f"中用户 {user_id} 的全部向量"
    )

def delete_points_by_knowledge_base(knowledge_base_id: int):
    client = get_qdrant_client()
    ensure_collection_exists()

    client.delete(
        collection_name=settings.QDRANT_COLLECTION_NAME,
        points_selector=FilterSelector(
            filter=Filter(
                must=[
                    FieldCondition(
                        key="knowledge_base_id",
                        match=MatchValue(
                            value=int(knowledge_base_id)
                        )
                    )
                ]
            )
        ),
        wait=True
    )