from fastapi import APIRouter, Depends, HTTPException
from typing import List, Optional
from pydantic import BaseModel
import aiosqlite
import uuid

from ..models.database import get_db, ConversationDB, MessageDB

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


class ConversationCreate(BaseModel):
    title: str
    knowledge_base_id: Optional[str] = None
    knowledge_base_name: Optional[str] = None


class MessageCreate(BaseModel):
    role: str
    content: str
    sources: Optional[str] = None


class ConversationResponse(BaseModel):
    id: str
    title: str
    knowledge_base_id: Optional[str]
    knowledge_base_name: Optional[str]
    created_at: str
    updated_at: str


class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    sources: Optional[str]
    created_at: str


@router.get("", response_model=List[ConversationResponse])
async def list_conversations(db: aiosqlite.Connection = Depends(get_db)):
    """获取所有对话列表"""
    return await ConversationDB.get_all(db)


@router.post("", response_model=ConversationResponse)
async def create_conversation(
    data: ConversationCreate,
    db: aiosqlite.Connection = Depends(get_db)
):
    """创建新对话"""
    conv_id = str(uuid.uuid4())
    return await ConversationDB.create(
        db, conv_id, data.title, data.knowledge_base_id, data.knowledge_base_name
    )


@router.get("/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: str,
    db: aiosqlite.Connection = Depends(get_db)
):
    """获取对话详情"""
    conv = await ConversationDB.get_by_id(db, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="对话不存在")
    return conv


@router.delete("/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    db: aiosqlite.Connection = Depends(get_db)
):
    """删除对话"""
    await ConversationDB.delete(db, conversation_id)
    return {"message": "删除成功"}


@router.get("/{conversation_id}/messages", response_model=List[MessageResponse])
async def get_messages(
    conversation_id: str,
    db: aiosqlite.Connection = Depends(get_db)
):
    """获取对话的所有消息"""
    return await MessageDB.get_by_conversation(db, conversation_id)


@router.post("/{conversation_id}/messages", response_model=MessageResponse)
async def add_message(
    conversation_id: str,
    data: MessageCreate,
    db: aiosqlite.Connection = Depends(get_db)
):
    """添加消息到对话"""
    # 验证对话存在
    conv = await ConversationDB.get_by_id(db, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="对话不存在")
    
    msg_id = str(uuid.uuid4())
    msg = await MessageDB.create(
        db, msg_id, conversation_id, data.role, data.content, data.sources
    )
    
    # 更新对话的更新时间
    await ConversationDB.update(db, conversation_id)
    
    return msg

