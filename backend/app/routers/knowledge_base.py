from fastapi import APIRouter, Depends, HTTPException
from typing import List
import uuid
import aiosqlite
from ..models.schemas import (
    KnowledgeBaseCreate, KnowledgeBaseUpdate, KnowledgeBaseResponse
)
from ..models.database import get_db, KnowledgeBaseDB
from ..services.vector_store import vector_store_service

router = APIRouter(prefix="/api/knowledge-bases", tags=["知识库管理"])


@router.get("", response_model=List[KnowledgeBaseResponse])
async def list_knowledge_bases(db: aiosqlite.Connection = Depends(get_db)):
    """获取所有知识库列表"""
    rows = await KnowledgeBaseDB.get_all(db)
    return [KnowledgeBaseResponse(
        id=row["id"],
        name=row["name"],
        description=row["description"],
        document_count=row["document_count"],
        status=row["status"],
        created_at=row["created_at"],
        updated_at=row["updated_at"]
    ) for row in rows]


@router.post("", response_model=KnowledgeBaseResponse)
async def create_knowledge_base(
    kb: KnowledgeBaseCreate, 
    db: aiosqlite.Connection = Depends(get_db)
):
    """创建新知识库"""
    kb_id = str(uuid.uuid4())
    result = await KnowledgeBaseDB.create(db, kb_id, kb.name, kb.description)
    return KnowledgeBaseResponse(
        id=result["id"],
        name=result["name"],
        description=result["description"],
        document_count=result["document_count"],
        status=result["status"],
        created_at=result["created_at"],
        updated_at=result["updated_at"]
    )


@router.get("/{kb_id}", response_model=KnowledgeBaseResponse)
async def get_knowledge_base(kb_id: str, db: aiosqlite.Connection = Depends(get_db)):
    """获取知识库详情"""
    row = await KnowledgeBaseDB.get_by_id(db, kb_id)
    if not row:
        raise HTTPException(status_code=404, detail="知识库不存在")
    return KnowledgeBaseResponse(
        id=row["id"],
        name=row["name"],
        description=row["description"],
        document_count=row["document_count"],
        status=row["status"],
        created_at=row["created_at"],
        updated_at=row["updated_at"]
    )


@router.put("/{kb_id}", response_model=KnowledgeBaseResponse)
async def update_knowledge_base(
    kb_id: str, 
    kb: KnowledgeBaseUpdate, 
    db: aiosqlite.Connection = Depends(get_db)
):
    """更新知识库"""
    existing = await KnowledgeBaseDB.get_by_id(db, kb_id)
    if not existing:
        raise HTTPException(status_code=404, detail="知识库不存在")
    
    update_data = kb.model_dump(exclude_unset=True)
    if update_data:
        await KnowledgeBaseDB.update(db, kb_id, **update_data)
    
    row = await KnowledgeBaseDB.get_by_id(db, kb_id)
    return KnowledgeBaseResponse(
        id=row["id"],
        name=row["name"],
        description=row["description"],
        document_count=row["document_count"],
        status=row["status"],
        created_at=row["created_at"],
        updated_at=row["updated_at"]
    )


@router.delete("/{kb_id}")
async def delete_knowledge_base(kb_id: str, db: aiosqlite.Connection = Depends(get_db)):
    """删除知识库"""
    existing = await KnowledgeBaseDB.get_by_id(db, kb_id)
    if not existing:
        raise HTTPException(status_code=404, detail="知识库不存在")
    
    # 删除向量存储
    vector_store_service.delete_knowledge_base(kb_id)
    
    # 删除数据库记录
    await KnowledgeBaseDB.delete(db, kb_id)
    
    return {"message": "删除成功"}

