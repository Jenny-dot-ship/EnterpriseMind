
from typing import Dict, Any

import jieba
from rank_bm25 import BM25Okapi

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.chunk import Chunk
from app.models.document import Document

from app.services.embedding_service import embed_texts
from app.services.qdrant_service import search_points_filtered


# 中文分词
def tokenize(text: str):
    return [
        word.strip()
        for word in jieba.lcut(text)
        if word.strip()
    ]


def hybrid_search(
    db: Session,
    query: str,
    user_id: int,
    knowledge_base_id: int,
    top_k: int = 5
) -> Dict[str, Any]:

    # ====================================
    # 1. BGE-M3 向量检索
    # ====================================

    query_vector = embed_texts([query])[0]

    vector_results = search_points_filtered(
        query_vector=query_vector,
        user_id=user_id,
        knowledge_base_id=knowledge_base_id,
        limit=20
    )

    # ====================================
    # 2. 从 MySQL 获取当前知识库的 Chunk
    # ====================================

    statement = (
        select(Chunk)
        .join(
            Document,
            Chunk.document_id == Document.id
        )
        .where(
            Chunk.user_id == user_id,
            Chunk.knowledge_base_id == knowledge_base_id,
            Document.status == "vectorized"
        )
        .order_by(Chunk.id.asc())
    )

    chunks = db.scalars(statement).all()

    # ====================================
    # 3. BM25 关键词检索
    # ====================================

    bm25_results = []

    query_tokens = tokenize(query)

    if chunks and query_tokens:

        corpus = [
            tokenize(chunk.content)
            for chunk in chunks
        ]

        if any(corpus):

            bm25 = BM25Okapi(corpus)

            scores = bm25.get_scores(query_tokens)

            # 只有存在非零匹配分数时才加入结果
            if any(float(score) != 0.0 for score in scores):

                ranked_indices = sorted(
                    range(len(chunks)),
                    key=lambda i: float(scores[i]),
                    reverse=True
                )[:20]

                for rank, index in enumerate(
                    ranked_indices,
                    start=1
                ):

                    bm25_results.append({
                        "chunk": chunks[index],
                        "rank": rank
                    })

    # ====================================
    # 4. RRF 融合排序
    # ====================================

    rrf_k = 60

    merged = {}

    # 向量检索结果
    for rank, point in enumerate(
        vector_results,
        start=1
    ):

        payload = point.payload or {}

        chunk_id = payload.get("chunk_id")

        if chunk_id is None:
            continue

        chunk_id = int(chunk_id)

        item = merged.setdefault(
            chunk_id,
            {
                "chunk_id": chunk_id,
                "document_id": int(payload.get("document_id", 0)),
                "chunk_index": int(payload.get("chunk_index", 0)),
                "content": payload.get("content", ""),
                "source_location": payload.get("source_location") or {},
                "vector_score": None,
                "bm25_rank": None,
                "rrf_score": 0.0
            }
        )

        item["vector_score"] = float(point.score)

        item["rrf_score"] += 1.0 / (rrf_k + rank)

    # BM25 检索结果
    for result in bm25_results:

        chunk = result["chunk"]
        rank = result["rank"]

        item = merged.setdefault(
            chunk.id,
            {
                "chunk_id": chunk.id,
                "document_id": chunk.document_id,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "source_location": chunk.source_location or {},
                "vector_score": None,
                "bm25_rank": None,
                "rrf_score": 0.0
            }
        )

        item["bm25_rank"] = rank

        item["rrf_score"] += 1.0 / (rrf_k + rank)

    # ====================================
    # 5. 最终排序
    # ====================================

    final_results = sorted(
        merged.values(),
        key=lambda x: x["rrf_score"],
        reverse=True
    )[:top_k]

    # 整理返回数据
    for item in final_results:

        item["score"] = round(
            item.pop("rrf_score"),
            8
        )

    return {
        "query": query,
        "results": final_results,
        "total": len(final_results)
    }
