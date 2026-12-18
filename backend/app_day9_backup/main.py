from fastapi import FastAPI

from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings

from app.api.v1.endpoints import (
    auth,
    users,
    knowledge_bases,
    documents,
    retrieval,
    mcp_agent,
    conversations
)


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="EnterpriseMind 企业级智能知识库问答系统"
)


# 跨域配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# 注册认证路由
app.include_router(
    auth.router,
    prefix=settings.API_V1_PREFIX
)

app.include_router(
    users.router,
    prefix=settings.API_V1_PREFIX
)

app.include_router(
    knowledge_bases.router,
    prefix=settings.API_V1_PREFIX
)

app.include_router(
    documents.router,
    prefix=settings.API_V1_PREFIX
)

app.include_router(
    retrieval.router,
    prefix=settings.API_V1_PREFIX
)

app.include_router(
    conversations.router,
    prefix=settings.API_V1_PREFIX
)

app.include_router(
    mcp_agent.router,
    prefix=settings.API_V1_PREFIX
)

@app.get("/")
async def root():

    return {
        "message": "Welcome to EnterpriseMind",
        "version": settings.APP_VERSION
    }


@app.get("/api/v1/health")
async def health_check():

    return {
        "status": "ok",
        "service": "EnterpriseMind",
        "message": "Backend is running"
    }