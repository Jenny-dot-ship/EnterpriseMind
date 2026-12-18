import re
import unicodedata
from copy import deepcopy


_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTI_BLANK_LINES = re.compile(r"\n{3,}")
_HORIZONTAL_SPACES = re.compile(r"[ \t]+")


def clean_text(text: str) -> str:
    """
    清洗文本，但保留数字、标点、单位、制度条款和段落边界。
    不在这里删除页眉页脚，也不做 OCR。
    """
    if text is None:
        return ""

    text = unicodedata.normalize("NFKC", str(text))
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00a0", " ").replace("\u3000", " ")
    text = _CONTROL_CHARS.sub("", text)

    cleaned_lines = []
    for line in text.split("\n"):
        line = _HORIZONTAL_SPACES.sub(" ", line).strip()
        cleaned_lines.append(line)

    text = "\n".join(cleaned_lines)
    text = _MULTI_BLANK_LINES.sub("\n\n", text)
    return text.strip()


def clean_blocks(blocks: list[dict]) -> list[dict]:
    """
    清洗解析器返回的 blocks，保留 block_index 和 source_location。
    输入结构：
      {"block_index": 0, "text": "...", "source_location": {...}}
    """
    cleaned = []

    for position, block in enumerate(blocks):
        text = clean_text(block.get("text", ""))
        if not text:
            continue

        cleaned.append({
            "block_index": block.get("block_index", position),
            "text": text,
            "source_location": deepcopy(
                block.get("source_location") or {}
            ),
        })

    return cleaned
