import argparse
from pathlib import Path
from statistics import mean

from app.services.document_parser import parse_document
from app.services.text_cleaner import clean_blocks
from app.services.text_splitter import split_blocks


def run_one(file_path: str):
    path = Path(file_path)

    print("\n" + "=" * 70)
    print("文件：", path.name)
    print("=" * 70)

    parsed = parse_document(path)
    cleaned = clean_blocks(parsed)

    print("解析块数量：", len(parsed))
    print("清洗后有效块数量：", len(cleaned))

    experiments = [
        (400, 50),
        (600, 100),
        (800, 100),
    ]

    for chunk_size, overlap in experiments:
        chunks = split_blocks(
            cleaned,
            chunk_size=chunk_size,
            chunk_overlap=overlap,
        )

        lengths = [item["char_count"] for item in chunks]

        print(
            f"\nChunk Size={chunk_size}, Overlap={overlap}"
        )
        print("Chunk 数量：", len(chunks))

        if lengths:
            print("最短长度：", min(lengths))
            print("平均长度：", round(mean(lengths), 2))
            print("最长长度：", max(lengths))

            print("第一个 Chunk 来源：")
            print(chunks[0]["source_location"])

            print("第一个 Chunk 内容预览：")
            print(chunks[0]["content"][:300])


def main():
    parser = argparse.ArgumentParser(
        description="EnterpriseMind Day 4 文档清洗与 Chunk 实验"
    )
    parser.add_argument("files", nargs="+", help="一个或多个待测试文件路径")
    args = parser.parse_args()

    for file_path in args.files:
        run_one(file_path)


if __name__ == "__main__":
    main()
