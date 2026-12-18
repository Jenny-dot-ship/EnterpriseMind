from copy import deepcopy
from langchain_text_splitters import RecursiveCharacterTextSplitter


DEFAULT_CHUNK_SIZE = 600
DEFAULT_CHUNK_OVERLAP = 100

# 中文优先按段落、换行和句子边界切分；最后才按字符切分。
DEFAULT_SEPARATORS = [
    "\n\n",
    "\n",
    "。", "！", "？",
    "；", "，", "、",
    " ",
    "",
]


def build_splitter(
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> RecursiveCharacterTextSplitter:
    if chunk_size <= 0:
        raise ValueError("chunk_size 必须大于 0")

    if chunk_overlap < 0:
        raise ValueError("chunk_overlap 不能小于 0")

    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap 必须小于 chunk_size")

    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,  # 当前按字符数计算，不是 token 数
        separators=DEFAULT_SEPARATORS,
        keep_separator=True,
        add_start_index=True,
    )


def _group_key(block: dict):
    """
    按来源边界分组，避免一个 Chunk 跨 PDF 页、Excel 工作表或 Word 章节。
    TXT 段落可以合并，但保留合并后的起止行号。
    """
    location = block.get("source_location") or {}

    if "page_number" in location:
        return ("pdf", location["page_number"])

    if "sheet_name" in location:
        return ("xlsx", location["sheet_name"])

    if "heading_path" in location:
        return ("docx", tuple(location.get("heading_path") or []))

    if "line_start" in location:
        return ("txt", "all")

    return ("other", block.get("block_index"))


def _make_group_location(group_blocks: list[dict]) -> dict:
    locations = [
        deepcopy(block.get("source_location") or {})
        for block in group_blocks
    ]
    first = deepcopy(locations[0]) if locations else {}

    if "page_number" in first:
        return {
            "page_number": first["page_number"],
            "block_indexes": [
                block.get("block_index") for block in group_blocks
            ],
        }

    if "sheet_name" in first:
        starts = [loc.get("row_start") for loc in locations
                  if loc.get("row_start") is not None]
        ends = [loc.get("row_end") for loc in locations
                if loc.get("row_end") is not None]
        return {
            "sheet_name": first["sheet_name"],
            "row_start": min(starts) if starts else None,
            "row_end": max(ends) if ends else None,
            "block_indexes": [
                block.get("block_index") for block in group_blocks
            ],
        }

    if "heading_path" in first:
        indexes = [loc.get("paragraph_index") for loc in locations
                   if loc.get("paragraph_index") is not None]
        return {
            "heading_path": first.get("heading_path", []),
            "paragraph_start": min(indexes) if indexes else None,
            "paragraph_end": max(indexes) if indexes else None,
            "block_indexes": [
                block.get("block_index") for block in group_blocks
            ],
        }

    if "line_start" in first:
        starts = [loc.get("line_start") for loc in locations
                  if loc.get("line_start") is not None]
        ends = [loc.get("line_end") for loc in locations
                if loc.get("line_end") is not None]
        encodings = sorted({
            loc.get("encoding") for loc in locations if loc.get("encoding")
        })
        return {
            "line_start": min(starts) if starts else None,
            "line_end": max(ends) if ends else None,
            "encoding": encodings[0] if len(encodings) == 1 else encodings,
            "block_indexes": [
                block.get("block_index") for block in group_blocks
            ],
        }

    return {
        "source_locations": locations,
        "block_indexes": [
            block.get("block_index") for block in group_blocks
        ],
    }


def _group_blocks(blocks: list[dict]) -> list[dict]:
    groups = []
    current_key = None
    current_blocks = []

    def flush():
        if not current_blocks:
            return
        groups.append({
            "text": "\n\n".join(
                block["text"] for block in current_blocks
                if block.get("text", "").strip()
            ),
            "source_location": _make_group_location(current_blocks),
        })

    for block in blocks:
        key = _group_key(block)

        if current_blocks and key != current_key:
            flush()
            current_blocks = []

        current_key = key
        current_blocks.append(block)

    flush()
    return groups


def split_blocks(
    blocks: list[dict],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[dict]:
    """
    将清洗后的解析 blocks 转为数据库可保存的 Chunk 列表。

    返回结构：
      {
        "chunk_index": 0,
        "content": "...",
        "source_location": {...},
        "char_count": 123
      }
    """
    splitter = build_splitter(chunk_size, chunk_overlap)
    groups = _group_blocks(blocks)

    output = []

    for group in groups:
        source_text = group["text"].strip()
        if not source_text:
            continue

        documents = splitter.create_documents(
            texts=[source_text],
            metadatas=[{"source_location": group["source_location"]}],
        )

        for doc in documents:
            content = doc.page_content.strip()
            if not content:
                continue

            metadata = doc.metadata
            location = deepcopy(metadata.get("source_location") or {})
            start_index = metadata.get("start_index")

            if start_index is not None:
                location["chunk_start_char"] = int(start_index)
                location["chunk_end_char"] = int(
                    start_index + len(doc.page_content)
                )

            output.append({
                "chunk_index": len(output),
                "content": content,
                "source_location": location,
                "char_count": len(content),
            })

    return output
