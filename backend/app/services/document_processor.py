import logging
from app.services.file_storage import resolve_stored_file_path
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.chunk import Chunk
from app.services.document_parser import parse_document
from app.services.text_cleaner import clean_blocks
from app.services.text_splitter import split_blocks


logger = logging.getLogger(__name__)


def process_document(
    db: Session,
    document: Document,
    chunk_size: int = 600,
    chunk_overlap: int = 100,
) -> int:
    """
    处理一个已经通过用户/知识库归属校验的 Document。
    返回本次生成的 Chunk 数量。

    处理顺序：
      uploaded/failed/completed -> processing
      解析 -> 清洗 -> 切分 -> 保存 Chunk -> completed

    重新处理采用幂等策略：新 Chunk 生成成功后，在同一事务中替换旧 Chunk。
    """
    document_id = document.id
    user_id = document.user_id
    knowledge_base_id = document.knowledge_base_id
    stored_file_path = document.file_path

    if document.status == "processing":
        raise ValueError("该文档正在处理中，请勿重复提交")

    document.status = "processing"
    document.error_message = None
    db.commit()

    try:
        # 1. 将数据库中的相对路径转换成绝对路径
        file_path = resolve_stored_file_path(stored_file_path)

        # 2. 检查文件是否真实存在
        if not file_path.is_file():
            raise FileNotFoundError(
                f"上传文件不存在：{file_path}"
            )

        # 3. 解析文档
        parsed_blocks = parse_document(file_path)

        cleaned_blocks = clean_blocks(parsed_blocks)

        if not cleaned_blocks:
            raise ValueError("文档解析后没有可用文本")

        chunk_items = split_blocks(
            cleaned_blocks,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

        if not chunk_items:
            raise ValueError("文本切分后没有生成有效 Chunk")

        # 先完成解析和切分，再在一个事务中替换旧 Chunk。
        db.execute(
            delete(Chunk).where(
                Chunk.document_id == document_id,
                Chunk.user_id == user_id,
                Chunk.knowledge_base_id == knowledge_base_id,
            )
        )

        for item in chunk_items:
            db.add(
                Chunk(
                    document_id=document_id,
                    knowledge_base_id=knowledge_base_id,
                    user_id=user_id,
                    chunk_index=item["chunk_index"],
                    content=item["content"],
                    source_location=item["source_location"],
                    char_count=item["char_count"],
                )
            )

        current_document = db.get(Document, document_id)
        if current_document is None:
            raise ValueError("处理过程中找不到原始文档记录")

        current_document.status = "completed"
        current_document.error_message = None

        db.commit()

        logger.info(
            "文档处理成功 document_id=%s chunks=%s",
            document_id,
            len(chunk_items),
        )

        return len(chunk_items)

    except Exception as exc:
        db.rollback()

        failed_document = db.get(Document, document_id)
        if failed_document is not None:
            failed_document.status = "failed"
            failed_document.error_message = str(exc)[:2000]

            try:
                db.commit()
            except Exception:
                db.rollback()
                logger.exception(
                    "更新文档失败状态失败 document_id=%s",
                    document_id,
                )

        logger.exception(
            "文档处理失败 document_id=%s",
            document_id,
        )
        raise
