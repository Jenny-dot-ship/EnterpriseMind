# 1. Python 基础镜像
FROM python:3.11-slim

# 2. 设置环境变量
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# 3. 设置工作目录
WORKDIR /app

# 4. 复制依赖文件
COPY requirements.txt .

# 5. 安装依赖
RUN pip install --no-cache-dir -r requirements.txt

# 6. 创建非 root 用户
RUN useradd --create-home --uid 10001 appuser

# 7. 复制项目代码
COPY --chown=appuser:appuser app ./app

# 8. 使用普通用户运行
USER appuser

# 9. 声明端口
EXPOSE 8000

# 10. 启动 FastAPI
CMD [
    "uvicorn",
    "app.main:app",
    "--host",
    "0.0.0.0",
    "--port",
    "8000"
]