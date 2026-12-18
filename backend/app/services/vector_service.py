from typing import List

from sqlalchemy import select
from sqlalchemy.orm import Session
from qdrant_client.models import PointStruct

from app.models.document import Document
from app.models.chunk import Chunk
from app.services.embedding_service1 import embed_texts
from app.services.qdrant_service import upsert_points, delete_points_by_document


def vectorize_document(db: Session, document: Document):
    # 1. 读取该文档的 chunks
    chunks = db.scalars(
        select(Chunk)
        .where(Chunk.document_id == document.id)
        .order_by(Chunk.chunk_index.asc())
    ).all()

    if not chunks:
        document.status = "failed"
        document.error_message = "该文档没有可向量化的 chunk"
        db.commit()
        raise ValueError("该文档没有可向量化的 chunk")

    # 2. 提取文本
    texts = [chunk.content for chunk in chunks]

    # 3. 生成向量
    vectors = embed_texts(texts)

    # 4. 删除该文档旧向量（避免重复）
    delete_points_by_document(document.id)

    # 5. 构建 Qdrant points
    points: List[PointStruct] = []

    for chunk, vector in zip(chunks, vectors):
        point_id = int(f"{document.id}{chunk.chunk_index:04d}")

        payload = {
            "user_id": chunk.user_id,
            "knowledge_base_id": document.knowledge_base_id,
            "document_id": document.id,
            "chunk_id": chunk.id,
            "chunk_index": chunk.chunk_index,
            "content": chunk.content,
            "source_location": chunk.source_location
        }

        points.append(
            PointStruct(
                id=point_id,
                vector=vector,
                payload=payload
            )
        )

    # 6. 写入 Qdrant
    upsert_points(points)

    # 7. 更新文档状态
    document.status = "vectorized"
    document.error_message = None
    db.commit()

    return {
        "document_id": document.id,
        "chunk_count": len(chunks),
        "vector_count": len(points),
        "status": document.status
    }