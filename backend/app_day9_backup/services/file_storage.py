from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile, HTTPException

from app.core.config import settings


# EnterpriseMind 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parents[3]


# 文件存储根目录
UPLOAD_ROOT = PROJECT_ROOT / "uploads" / "documents"


# 允许上传的文件类型
ALLOWED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".xlsx"
}


# 单个文件最大大小
MAX_FILE_SIZE = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024


def get_safe_filename(filename: str | None) -> str:

    if not filename:

        raise HTTPException(
            status_code=400,
            detail="文件名不能为空"
        )

    # 统一处理 Windows 和 Linux 路径分隔符
    filename = filename.replace("\\", "/")

    filename = filename.split("/")[-1].strip()

    if not filename or filename in {".", ".."}:

        raise HTTPException(
            status_code=400,
            detail="文件名无效"
        )

    return filename[:255]


async def save_upload_file(

    upload_file: UploadFile,

    user_id: int

):

    original_filename = get_safe_filename(
        upload_file.filename
    )

    extension = Path(original_filename).suffix.lower()

    # 文件类型检查
    if extension not in ALLOWED_EXTENSIONS:

        raise HTTPException(
            status_code=400,
            detail="不支持的文件类型，仅支持 PDF、DOCX、TXT、XLSX"
        )

    # 为每个用户建立独立目录
    user_dir = UPLOAD_ROOT / str(user_id)

    user_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    # 生成 UUID 文件名
    stored_filename = (
        f"{uuid4().hex}{extension}"
    )

    file_path = user_dir / stored_filename

    total_size = 0

    try:

        # 分块读取，避免一次性把大文件全部读入内存
        with file_path.open("wb") as output_file:

            while True:

                chunk = await upload_file.read(
                    1024 * 1024
                )

                if not chunk:

                    break

                total_size += len(chunk)

                if total_size > MAX_FILE_SIZE:

                    raise HTTPException(
                        status_code=413,
                        detail=(
                            f"文件超过最大限制 "
                            f"{settings.MAX_UPLOAD_SIZE_MB} MB"
                        )
                    )

                output_file.write(chunk)

        if total_size == 0:

            raise HTTPException(
                status_code=400,
                detail="不能上传空文件"
            )

    except Exception:

        # 失败时清理不完整文件
        file_path.unlink(missing_ok=True)

        raise

    finally:

        await upload_file.close()

    # 保存相对路径，而不是服务器绝对路径
    relative_path = file_path.relative_to(
        PROJECT_ROOT
    ).as_posix()

    return {
        "original_filename": original_filename,

        "stored_filename": stored_filename,

        "file_path": relative_path,

        "file_type": extension.lstrip("."),

        "file_size": total_size
    }


def delete_stored_file(relative_path: str):

    candidate = (
        PROJECT_ROOT / relative_path
    ).resolve()

    allowed_root = UPLOAD_ROOT.resolve()

    # 防止路径穿越，禁止删除上传目录之外的文件
    if not candidate.is_relative_to(allowed_root):

        raise ValueError("非法文件删除路径")

    candidate.unlink(missing_ok=True)





def resolve_stored_file_path(relative_path: str) -> Path:
    """
    将数据库中保存的相对路径转换为绝对路径。

    数据库存储：
        uploads/documents/1/xxx.pdf

    实际解析：
        EnterpriseMind/uploads/documents/1/xxx.pdf

    同时限制只能读取 uploads/documents 目录内的文件。
    """

    if not relative_path:
        raise ValueError("文件存储路径不能为空")

    candidate = Path(relative_path)

    # 相对路径统一以 EnterpriseMind 项目根目录为基准
    if not candidate.is_absolute():
        candidate = PROJECT_ROOT / candidate

    candidate = candidate.resolve()

    allowed_root = UPLOAD_ROOT.resolve()

    # 防止路径穿越，禁止读取上传目录之外的文件
    try:
        candidate.relative_to(allowed_root)
    except ValueError:
        raise ValueError("非法文件读取路径")

    return candidate
