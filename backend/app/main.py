from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from .config import settings
from .models.database import init_db
from .routers import knowledge_base, documents, chat, settings as settings_router, conversations


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时初始化数据库
    await init_db()

    # 预加载jieba词典，避免首次查询时延迟
    print("🔤 正在加载jieba分词词典...")
    import jieba
    jieba.initialize()
    print("✅ jieba词典加载完成")

    print(f"✅ {settings.APP_NAME} 启动成功")
    print(f"📚 向量存储目录: {settings.CHROMA_PERSIST_DIR}")
    print(f"📁 文件上传目录: {settings.UPLOAD_DIR}")
    yield
    # 关闭时清理资源
    print(f"👋 {settings.APP_NAME} 已关闭")


app = FastAPI(
    title=settings.APP_NAME,
    description="基于大模型的企业知识库系统API",
    version="1.0.0",
    lifespan=lifespan
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost",
        "http://127.0.0.1",
        "http://localhost:80",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(knowledge_base.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(settings_router.router)
app.include_router(conversations.router)


@app.get("/")
async def root():
    """健康检查"""
    return {
        "message": f"欢迎使用{settings.APP_NAME}",
        "status": "running",
        "version": "1.0.0"
    }


@app.get("/api/health")
async def health_check():
    """健康检查接口"""
    return {"status": "healthy"}

