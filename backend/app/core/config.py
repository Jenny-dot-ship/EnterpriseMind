from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "EnterpriseMind"

    MAX_UPLOAD_SIZE_MB: int = 20

    # Qdrant 本地持久化目录
    QDRANT_LOCAL_PATH: str = "data/qdrant_storage"

    # 默认集合名
    QDRANT_COLLECTION_NAME: str = "enterprise_chunks"

    # 向量模型名
    EMBEDDING_MODEL_NAME: str = r"C:\Users\29444\EnterpriseMind\models\bge-m3"

    APP_NAME: str = "EnterpriseMind"

    APP_VERSION: str = "1.0.0"

    API_V1_PREFIX: str = "/api/v1"

    DEBUG: bool = True

    FRONTEND_ORIGINS: list[str] = [
        "http://localhost:5173"
    ]

    # MySQL 配置
    MYSQL_HOST: str = "localhost"

    MYSQL_PORT: int = 3306

    MYSQL_USER: str

    MYSQL_PASSWORD: str

    MYSQL_DATABASE: str

    MAX_UPLOAD_SIZE_MB: int = 20

    # =========================
    # 智谱 GLM 配置
    # =========================

    ZHIPUAI_API_KEY: str = "ba038f9d11774933951af94d116f1c3a.1ODffnaLCrJy3blK"

    ZHIPUAI_BASE_URL: str = (
        "https://open.bigmodel.cn/api/paas/v4/"
    )

    ZHIPUAI_MODEL: str = "glm-5.4"

    # JWT 配置
    JWT_SECRET_KEY: str

    JWT_ALGORITHM: str = "HS256"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    MCP_SERVER_URL: str = "http://127.0.0.1:8010/mcp"

    REDIS_URL: str = "redis://127.0.0.1:6379/0"

    MAX_UPLOAD_SIZE_MB: int = 10

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()