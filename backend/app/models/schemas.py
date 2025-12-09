from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class KnowledgeBaseStatus(str, Enum):
    ACTIVE = "active"
    BUILDING = "building"
    INACTIVE = "inactive"


class DocumentStatus(str, Enum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


# 知识库相关模型
class KnowledgeBaseCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None


class KnowledgeBaseUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None


class KnowledgeBaseResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    document_count: int = 0
    status: KnowledgeBaseStatus = KnowledgeBaseStatus.INACTIVE
    created_at: datetime
    updated_at: datetime


# 文档相关模型
class DocumentResponse(BaseModel):
    id: str
    name: str
    file_type: str
    size: str
    knowledge_base_id: str
    knowledge_base_name: str
    status: DocumentStatus
    progress: int = 0
    uploaded_at: datetime


# 聊天相关模型
class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    knowledge_base_id: str
    history: Optional[List[dict]] = None
    document_id: Optional[str] = None  # 可选：只检索特定文档


class Source(BaseModel):
    content: str
    source: str
    score: Optional[float] = None


class ChatResponse(BaseModel):
    answer: str
    sources: List[Source] = []


# 系统配置模型
class SystemConfigUpdate(BaseModel):
    llm_model: Optional[str] = None
    temperature: Optional[float] = Field(None, ge=0, le=2)
    max_tokens: Optional[int] = Field(None, ge=100, le=8192)
    top_k: Optional[int] = Field(None, ge=1, le=20)
    score_threshold: Optional[float] = Field(None, ge=0, le=1)
    system_prompt: Optional[str] = None


class SystemConfigResponse(BaseModel):
    llm_model: str
    temperature: float
    max_tokens: int
    top_k: int
    score_threshold: float
    system_prompt: str

