import io
import zipfile

from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.core.config import settings


MAX_SIZE = (
    settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
)

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".xlsx"
}

MAX_ZIP_FILES = 1000

MAX_UNCOMPRESSED_SIZE = 100 * 1024 * 1024


def validate_file_bytes(
    filename: str,
    content: bytes
):

    if not filename:
        raise HTTPException(
            status_code=400,
            detail="文件名不能为空"
        )

    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="不支持的文件类型"
        )

    if not content:
        raise HTTPException(
            status_code=400,
            detail="文件内容为空"
        )

    if len(content) > MAX_SIZE:
        raise HTTPException(
            status_code=413,
            detail="文件超过大小限制"
        )

    # PDF 文件头校验
    if extension == ".pdf":

        if b"%PDF-" not in content[:1024]:

            raise HTTPException(
                status_code=400,
                detail="PDF 文件格式无效"
            )

    # TXT 文件检查
    elif extension == ".txt":

        if b"\x00" in content[:8192]:

            raise HTTPException(
                status_code=400,
                detail="TXT 文件包含异常二进制内容"
            )

    # DOCX 和 XLSX 均属于 ZIP 容器
    elif extension in {".docx", ".xlsx"}:

        try:

            with zipfile.ZipFile(
                io.BytesIO(content)
            ) as archive:

                infos = archive.infolist()

                if len(infos) > MAX_ZIP_FILES:
                    raise HTTPException(
                        status_code=400,
                        detail="压缩包内部文件数量异常"
                    )

                total_size = sum(
                    item.file_size
                    for item in infos
                )

                if total_size > MAX_UNCOMPRESSED_SIZE:
                    raise HTTPException(
                        status_code=400,
                        detail="文档解压后体积过大"
                    )

                if any(item.flag_bits & 0x1 for item in infos):
                    raise HTTPException(
                        status_code=400,
                        detail="不允许上传加密文档"
                    )

                names = set(archive.namelist())

                if extension == ".docx":

                    if "word/document.xml" not in names:
                        raise HTTPException(
                            status_code=400,
                            detail="DOCX 文件结构无效"
                        )

                if extension == ".xlsx":

                    if "xl/workbook.xml" not in names:
                        raise HTTPException(
                            status_code=400,
                            detail="XLSX 文件结构无效"
                        )

                for item in infos:

                    if item.file_size > 0:

                        ratio = (
                            item.file_size /
                            max(item.compress_size, 1)
                        )

                        if ratio > 200:
                            raise HTTPException(
                                status_code=400,
                                detail="文档压缩比例异常"
                            )

        except HTTPException:
            raise

        except (
            zipfile.BadZipFile,
            OSError
        ) as e:

            raise HTTPException(
                status_code=400,
                detail="Office 文档结构无效"
            ) from e


async def validate_upload_file(
    upload: UploadFile
):

    content = await upload.read(
        MAX_SIZE + 1
    )

    await upload.seek(0)

    validate_file_bytes(
        upload.filename,
        content
    )