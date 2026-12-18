from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    ForeignKey,
    BigInteger,
    Text,
    func
)

from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Document(Base):

    __tablename__ = "documents"

    # 文档 ID
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    # 所属知识库
    knowledge_base_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "knowledge_bases.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    # 上传用户
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # 原始文件名
    original_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    # 服务器实际存储文件名
    stored_filename: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False
    )

    # 文件存储路径
    file_path: Mapped[str] = mapped_column(
        String(1000),
        nullable=False
    )

    # 文件类型
    file_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    # 文件大小（字节）
    file_size: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False
    )

    # 文件处理状态
    status: Mapped[str] = mapped_column(
        String(30),
        default="uploaded",
        nullable=False
    )

    # 错误信息
    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    # 上传时间
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )