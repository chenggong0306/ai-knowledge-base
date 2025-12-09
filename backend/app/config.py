from pydantic_settings import BaseSettings
from typing import Optional
import os
from dotenv import load_dotenv

load_dotenv()


class Settings(BaseSettings):
    """应用配置"""
    # 应用配置
    APP_NAME: str = "企业知识库系统"
    DEBUG: bool = True
    
    # DeepSeek LLM 配置
    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "")
    DEEPSEEK_BASE_URL: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
    LLM_MODEL: str = "deepseek-chat"
    LLM_TEMPERATURE: float = 0.7
    LLM_MAX_TOKENS: int = 2048
    
    # Embedding 配置
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")
    EMBEDDING_MODEL_API_KEY: str = os.getenv("EMBEDDING_MODEL_API_KEY", "")
    EMBEDDING_MODEL_BASE_URL: str = os.getenv("EMBEDDING_MODEL_BASE_URL", "https://api.siliconflow.cn/v1").rstrip(",")
    
    # 向量数据库配置
    CHROMA_PERSIST_DIR: str = "./data/chroma"
    
    # 文件上传配置
    UPLOAD_DIR: str = "./data/uploads"
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    ALLOWED_EXTENSIONS: set = {".pdf", ".docx", ".doc", ".txt", ".md", ".xlsx", ".xls"}
    
    # RAG 配置
    CHUNK_SIZE: int = 500
    CHUNK_OVERLAP: int = 50
    TOP_K: int = 5
    SCORE_THRESHOLD: float = 0.3  # 降低阈值，避免过滤掉有效结果
    
    # 数据库配置
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/knowledge.db"
    
    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()

# 确保数据目录存在
os.makedirs(settings.CHROMA_PERSIST_DIR, exist_ok=True)
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
os.makedirs("./data", exist_ok=True)

