from typing import List

from FlagEmbedding import BGEM3FlagModel
from app.core.config import settings

_model = None


def get_embedding_model():
    global _model
    if _model is None:
        print("正在加载 BGE-M3 模型...")
        _model = BGEM3FlagModel(
            settings.EMBEDDING_MODEL_NAME,
            use_fp16=False,
            local_files_only = True
        )
        print("BGE-M3 模型加载成功")
    return _model


def embed_texts(texts: List[str]) -> List[List[float]]:
    if not texts:
        return []

    model = get_embedding_model()

    result = model.encode(
        texts,
        batch_size=8,
        max_length=8192
    )

    dense_vecs = result["dense_vecs"]
    return [vec.tolist() if hasattr(vec, "tolist") else list(vec) for vec in dense_vecs]


def embed_single_text(text: str) -> List[float]:
    vectors = embed_texts([text])
    return vectors[0]