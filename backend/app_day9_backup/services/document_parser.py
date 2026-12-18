
import re
import argparse
from pathlib import Path

import pymupdf as fitz
from docx import Document as DocxDocument
from docx.oxml.text.paragraph import CT_P
from docx.oxml.table import CT_Tbl
from docx.table import Table
from docx.text.paragraph import Paragraph
from openpyxl import load_workbook
from charset_normalizer import from_bytes


# =====================================================
# 1. 统一解析结果
# =====================================================

def make_block(text, source_location, block_index):
    """
    统一每个文本块的数据结构。
    """
    text = text.strip()

    if not text:
        return None

    return {
        "block_index": block_index,
        "text": text,
        "source_location": source_location
    }


# =====================================================
# 2. PDF 解析
# =====================================================

def parse_pdf(file_path):
    """
    使用 PyMuPDF 提取 PDF 每一页的文本。
    保留原始页码。
    """

    blocks = []

    with fitz.open(str(file_path)) as pdf:

        for page_index, page in enumerate(pdf):

            text = page.get_text("text")

            block = make_block(
                text=text,
                source_location={
                    "page_number": page_index + 1
                },
                block_index=len(blocks)
            )

            if block:
                blocks.append(block)

    if not blocks:
        raise ValueError(
            "PDF 未提取到文本，可能是扫描版 PDF，需要 OCR"
        )

    return blocks


# =====================================================
# 3. Word 解析
# =====================================================

def iter_docx_blocks(document):
    """
    按原始文档顺序遍历 Word 段落和表格。
    """

    for child in document.element.body.iterchildren():

        if isinstance(child, CT_P):
            yield Paragraph(child, document)

        elif isinstance(child, CT_Tbl):
            yield Table(child, document)


def parse_docx(file_path):
    """
    提取 Word 段落、标题和表格。
    """

    document = DocxDocument(str(file_path))

    blocks = []
    heading_path = []
    paragraph_index = 0
    table_index = 0

    for item in iter_docx_blocks(document):

        # -------------------------------
        # 普通段落
        # -------------------------------

        if isinstance(item, Paragraph):

            text = item.text.strip()

            if not text:
                paragraph_index += 1
                continue

            style_name = (
                item.style.name
                if item.style is not None
                else ""
            )

            # 识别 Word 标题级别
            match = re.search(
                r"Heading\s+(\d+)",
                style_name,
                re.IGNORECASE
            )

            if match:

                level = int(match.group(1))

                heading_path = heading_path[:level - 1]

                heading_path.append(text)

            block = make_block(
                text=text,
                source_location={
                    "paragraph_index": paragraph_index,
                    "heading_path": list(heading_path)
                },
                block_index=len(blocks)
            )

            if block:
                blocks.append(block)

            paragraph_index += 1

        # -------------------------------
        # 表格
        # -------------------------------

        elif isinstance(item, Table):

            rows = []

            for row in item.rows:

                values = [
                    cell.text.strip().replace("\n", " ")
                    for cell in row.cells
                ]

                if any(values):
                    rows.append(values)

            if not rows:
                table_index += 1
                continue

            headers = rows[0]

            lines = [
                f"表格 {table_index + 1}"
            ]

            if len(rows) == 1:

                lines.append(
                    "表头：" + " | ".join(headers)
                )

            else:

                for row_index, row in enumerate(
                    rows[1:],
                    start=2
                ):

                    fields = []

                    for col_index, value in enumerate(row):

                        if not value:
                            continue

                        header = (
                            headers[col_index]
                            if col_index < len(headers)
                            and headers[col_index]
                            else f"列{col_index + 1}"
                        )

                        fields.append(
                            f"{header}：{value}"
                        )

                    if fields:

                        lines.append(
                            f"第{row_index}行：" +
                            "；".join(fields)
                        )

            table_text = "\n".join(lines)

            block = make_block(
                text=table_text,
                source_location={
                    "table_index": table_index,
                    "row_start": 1,
                    "row_end": len(rows),
                    "heading_path": list(heading_path)
                },
                block_index=len(blocks)
            )

            if block:
                blocks.append(block)

            table_index += 1

    if not blocks:
        raise ValueError("Word 文档没有提取到有效文本")

    return blocks


# =====================================================
# 4. Excel 解析
# =====================================================

def parse_xlsx(file_path):
    """
    提取 Excel 多个工作表中的数据。
    保留工作表名称和行号。
    """

    workbook = load_workbook(
        filename=str(file_path),
        read_only=True,
        data_only=True
    )

    blocks = []

    try:

        for worksheet in workbook.worksheets:

            non_empty_rows = []

            for row_index, row in enumerate(
                worksheet.iter_rows(values_only=True),
                start=1
            ):

                values = [
                    "" if value is None else str(value).strip()
                    for value in row
                ]

                if any(values):
                    non_empty_rows.append(
                        (row_index, values)
                    )

            if not non_empty_rows:
                continue

            # 第一条非空行作为表头
            header_row_index, headers = non_empty_rows[0]

            lines = [
                f"工作表：{worksheet.title}",
                "表头：" + " | ".join(headers)
            ]

            for row_index, values in non_empty_rows[1:]:

                fields = []

                for col_index, value in enumerate(values):

                    if not value:
                        continue

                    header = (
                        headers[col_index]
                        if col_index < len(headers)
                        and headers[col_index]
                        else f"列{col_index + 1}"
                    )

                    fields.append(
                        f"{header}：{value}"
                    )

                if fields:

                    lines.append(
                        f"第{row_index}行：" +
                        "；".join(fields)
                    )

            text = "\n".join(lines)

            block = make_block(
                text=text,
                source_location={
                    "sheet_name": worksheet.title,
                    "row_start": header_row_index,
                    "row_end": non_empty_rows[-1][0]
                },
                block_index=len(blocks)
            )

            if block:
                blocks.append(block)

    finally:
        workbook.close()

    if not blocks:
        raise ValueError("Excel 文件没有提取到有效数据")

    return blocks


# =====================================================
# 5. TXT 解析
# =====================================================

def read_txt(file_path):
    """
    使用 charset-normalizer 自动识别编码。
    """

    raw_data = Path(file_path).read_bytes()

    if not raw_data:
        raise ValueError("TXT 文件为空")

    result = from_bytes(raw_data).best()

    if result is not None:

        return str(result), result.encoding

    # 自动检测失败时进行编码回退
    for encoding in [
        "utf-8-sig",
        "gb18030",
        "utf-8"
    ]:

        try:

            return (
                raw_data.decode(encoding),
                encoding
            )

        except UnicodeDecodeError:
            continue

    raise ValueError("TXT 文件编码无法识别")


def parse_txt(file_path):
    """
    提取 TXT 文本。
    按段落组织，并保存行号。
    """

    text, encoding = read_txt(file_path)

    lines = text.splitlines()

    blocks = []

    current_lines = []
    start_line = None

    def save_paragraph(end_line):

        if not current_lines:
            return

        block = make_block(
            text="\n".join(current_lines),
            source_location={
                "line_start": start_line,
                "line_end": end_line,
                "encoding": encoding
            },
            block_index=len(blocks)
        )

        if block:
            blocks.append(block)

    for line_index, line in enumerate(lines, start=1):

        if line.strip():

            if start_line is None:
                start_line = line_index

            current_lines.append(line)

        else:

            save_paragraph(line_index - 1)

            current_lines = []
            start_line = None

    # 保存最后一个段落
    save_paragraph(len(lines))

    if not blocks:
        raise ValueError("TXT 文件没有有效文本")

    return blocks


# =====================================================
# 6. 统一文档解析入口
# =====================================================

def parse_document(file_path):
    """
    根据扩展名自动选择解析器。
    """

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"文件不存在：{file_path}"
        )

    if not file_path.is_file():
        raise ValueError("输入路径不是文件")

    suffix = file_path.suffix.lower()

    parser_map = {
        ".pdf": parse_pdf,
        ".docx": parse_docx,
        ".xlsx": parse_xlsx,
        ".txt": parse_txt
    }

    parser = parser_map.get(suffix)

    if parser is None:
        raise ValueError(
            f"暂不支持该文件格式：{suffix}"
        )

    blocks = parser(file_path)

    return blocks


# =====================================================
# 7. 命令行测试入口
# =====================================================

if __name__ == "__main__":

    argument_parser = argparse.ArgumentParser(
        description="EnterpriseMind 文档解析测试"
    )

    argument_parser.add_argument(
        "file_path",
        help="需要解析的文件路径"
    )

    args = argument_parser.parse_args()

    try:

        results = parse_document(args.file_path)

        print("\n========== 文档解析成功 ==========")

        print("文件：", args.file_path)

        print("解析块数量：", len(results))

        for block in results:

            print("\n------------------------------")

            print(
                "Block Index:",
                block["block_index"]
            )

            print(
                "Source:",
                block["source_location"]
            )

            print("Text:")

            print(block["text"][:500])

        print("\n========== 测试完成 ==========")

    except Exception as error:

        print("\n========== 文档解析失败 ==========")

        print(type(error).__name__, str(error))

        raise
