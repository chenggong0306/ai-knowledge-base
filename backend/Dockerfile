# 后端 Dockerfile - 使用 uv 管理环境
FROM python:3.12-slim

WORKDIR /app

# 安装系统依赖和 uv
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && curl -LsSf https://astral.sh/uv/install.sh | sh

# 添加 uv 到 PATH
ENV PATH="/root/.local/bin:$PATH"

# 复制依赖文件
COPY pyproject.toml uv.lock ./

# 使用 uv 同步依赖（基于 lock 文件，确保可重现）
RUN uv sync 

# 复制应用代码
COPY backend/app ./app

# 创建数据目录
RUN mkdir -p /app/data/chroma /app/data/uploads

# 预下载 jieba 词典
RUN uv run python -c "import jieba; jieba.initialize()"

# 复制本地预下载的 tiktoken 编码文件
ENV TIKTOKEN_CACHE_DIR=/app/.tiktoken_cache
COPY backend/tiktoken_cache/ $TIKTOKEN_CACHE_DIR/

# 暴露端口
EXPOSE 8000

# 启动命令 - 使用 uv run 运行
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

