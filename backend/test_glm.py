
from app.services.llm_service import generate_answer


messages = [
    {
        "role": "system",
        "content": "你是一个企业知识库助手。"
    },
    {
        "role": "user",
        "content": "请简要介绍什么是 RAG。"
    }
]


if __name__ == "__main__":

    print("========== GLM 测试 ==========")

    answer = generate_answer(messages)

    print("\n模型回答：")

    print(answer)

    print("\nGLM 测试成功！")
