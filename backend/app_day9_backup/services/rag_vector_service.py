
import uuid

from qdrant_client import models

from app.services.embedding_service import embed_texts

from app.services.vector_store import (
    get_qdrant_client,
    COLLECTION_NAME,
    VECTOR_SIZE
)


def index_chunks(chunks):
    """
    将 Day 4 生成的 Chunk 向量化并保存到 Qdrant。

    chunks 中每条记录需要包含：
    document_id
    user_id
    knowledge_base_id
    chunk_index
    content
    char_count
    source_location
    """

    if not chunks:
        return 0

    normalized_chunks = []

    for chunk in chunks:

        content = str(
            chunk.get("content") or ""
        ).strip()

        if not content:
            continue

        required_fields = [
            "document_id",
            "user_id",
            "knowledge_base_id",
            "chunk_index"
        ]

        for field in required_fields:
            if chunk.get(field) is None:
                raise ValueError(
                    f"Chunk 缺少必要字段：{field}"
                )

        user_id = str(chunk["user_id"])
        kb_id = str(chunk["knowledge_base_id"])
        document_id = str(chunk["document_id"])
        chunk_index = int(chunk["chunk_index"])

        source_location = (
            chunk.get("source_location") or {}
        )

        if not isinstance(source_location, dict):
            source_location = {
                "raw": str(source_location)
            }

        normalized_chunks.append({
            "user_id": user_id,
            "knowledge_base_id": kb_id,
            "document_id": document_id,
            "chunk_index": chunk_index,
            "content": content,
            "char_count": int(
                chunk.get("char_count") or len(content)
            ),
            "source_location": source_location
        })

    if not normalized_chunks:
        return 0

    # 1. 提取文本
    texts = [
        chunk["content"]
        for chunk in normalized_chunks
    ]

    # 2. 文本向量化
    vectors = embed_texts(texts)

    # 3. 构建 Qdrant 数据点
    points = []

    for chunk, vector in zip(
        normalized_chunks,
        vectors
    ):

        if len(vector) != VECTOR_SIZE:
            raise ValueError("向量维度不正确")

        # 使用确定性 UUID，重复执行时不会无限增加重复点
        point_id = str(
            uuid.uuid5(
                uuid.NAMESPACE_URL,
                (
                    f"EnterpriseMind:"
                    f"{chunk['user_id']}:"
                    f"{chunk['knowledge_base_id']}:"
                    f"{chunk['document_id']}:"
                    f"{chunk['chunk_index']}"
                )
            )
        )

        payload = {
            "user_id": chunk["user_id"],
            "knowledge_base_id": chunk["knowledge_base_id"],
            "document_id": chunk["document_id"],
            "chunk_index": chunk["chunk_index"],
            "content": chunk["content"],
            "char_count": chunk["char_count"],
            "source_location": chunk["source_location"]
        }

        points.append(
            models.PointStruct(
                id=point_id,
                vector=vector,
                payload=payload
            )
        )

    # 4. 分批写入
    client = get_qdrant_client()

    batch_size = 32

    for start in range(0, len(points), batch_size):

        batch = points[
            start:start + batch_size
        ]

        client.upsert(
            collection_name=COLLECTION_NAME,
            points=batch,
            wait=True
        )

    print(
        f"成功写入 {len(points)} 条向量"
    )

    return len(points)


def search_chunks(
    query_text,
    user_id,
    knowledge_base_id,
    top_k=5
):
    """
    根据用户问题进行向量检索。

    同时限制 user_id 和 knowledge_base_id。
    """

    if not query_text.strip():
        return []

    # 1. 将问题转换为向量
    query_vector = embed_texts([
        query_text
    ])[0]

    # 2. 获取客户端
    client = get_qdrant_client()

    # 3. 构建用户隔离过滤条件
    query_filter = models.Filter(
        must=[
            models.FieldCondition(
                key="user_id",
                match=models.MatchValue(
                    value=str(user_id)
                )
            ),
            models.FieldCondition(
                key="knowledge_base_id",
                match=models.MatchValue(
                    value=str(knowledge_base_id)
                )
            )
        ]
    )

    # 4. 执行相似度检索
    response = client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector,
        query_filter=query_filter,
        limit=top_k,
        with_payload=True
    )

    # 5. 整理结果
    results = []

    for point in response.points:

        payload = point.payload or {}

        results.append({
            "score": float(point.score),
            "content": payload.get("content"),
            "document_id": payload.get("document_id"),
            "chunk_index": payload.get("chunk_index"),
            "source_location": payload.get(
                "source_location"
            ),
            "knowledge_base_id": payload.get(
                "knowledge_base_id"
            )
        })

    return results
