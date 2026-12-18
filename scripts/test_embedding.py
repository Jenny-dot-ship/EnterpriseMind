
from backend.app.services.embedding_service import embed_texts


def main():

    texts = [
        "公司的年假制度是什么？",
        "员工每年可以享受多少天带薪年休假？",
        "公司的员工考勤制度是什么？"
    ]

    vectors = embed_texts(texts)

    print("========== Embedding 测试 ==========")

    print("输入文本数量：", len(texts))

    print("向量数量：", len(vectors))

    print("向量维度：", len(vectors[0]))

    for i, vector in enumerate(vectors):

        print(f"\n文本 {i + 1}：{texts[i]}")

        print("向量前 8 个值：", vector[:8])

        print("向量长度：", len(vector))

    assert len(vectors) == 3

    assert all(len(v) == 1024 for v in vectors)

    print("\nEmbedding 测试成功！")


if __name__ == "__main__":
    main()
