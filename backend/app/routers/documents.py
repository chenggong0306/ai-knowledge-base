from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from typing import List, Optional
import uuid
import os
import aiosqlite
from ..models.schemas import DocumentResponse
from ..models.database import get_db, DocumentDB, KnowledgeBaseDB
from ..services.document_parser import document_parser
from ..services.vector_store import vector_store_service
from ..config import settings

router = APIRouter(prefix="/api/documents", tags=["文档管理"])


def format_file_size(size: int) -> str:
    """格式化文件大小"""
    if size < 1024:
        return f"{size} B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    else:
        return f"{size / 1024 / 1024:.2f} MB"


async def get_background_db():
    """获取后台任务使用的数据库连接"""
    from ..models.database import DATABASE_PATH
    db = await aiosqlite.connect(DATABASE_PATH)
    db.row_factory = aiosqlite.Row  # 设置row_factory使结果可以转换为dict
    return db


async def process_document(doc_id: str, file_path: str, file_name: str, knowledge_base_id: str):
    """后台处理文档"""
    from ..models.database import DATABASE_PATH

    try:
        db = await get_background_db()
        try:
            # 更新状态为处理中
            await DocumentDB.update_status(db, doc_id, "processing", 30)
        finally:
            await db.close()

        # 解析文档
        documents = document_parser.parse(file_path, file_name)

        db = await get_background_db()
        try:
            await DocumentDB.update_status(db, doc_id, "processing", 60)
        finally:
            await db.close()

        # 添加到向量存储
        chunk_count = vector_store_service.add_documents(knowledge_base_id, documents, doc_id)

        db = await get_background_db()
        try:
            # 更新文档状态
            await DocumentDB.update_status(db, doc_id, "completed", 100)

            # 更新知识库文档数量和状态
            kb = await KnowledgeBaseDB.get_by_id(db, knowledge_base_id)
            if kb:
                await KnowledgeBaseDB.update(
                    db, knowledge_base_id,
                    document_count=kb["document_count"] + 1,
                    status="active"
                )
        finally:
            await db.close()

        print(f"文档处理完成: {file_name}, 生成 {chunk_count} 个文本块")

    except Exception as e:
        print(f"文档处理失败: {e}")
        db = await get_background_db()
        try:
            await DocumentDB.update_status(db, doc_id, "failed", 0)
        finally:
            await db.close()


@router.get("", response_model=List[DocumentResponse])
async def list_documents(
    knowledge_base_id: Optional[str] = None,
    db: aiosqlite.Connection = Depends(get_db)
):
    """获取文档列表"""
    rows = await DocumentDB.get_all(db, knowledge_base_id)
    return [DocumentResponse(
        id=row["id"],
        name=row["name"],
        file_type=row["file_type"],
        size=row["size"],
        knowledge_base_id=row["knowledge_base_id"],
        knowledge_base_name=row["knowledge_base_name"],
        status=row["status"],
        progress=row["progress"],
        uploaded_at=row["uploaded_at"]
    ) for row in rows]


@router.post("/upload", response_model=DocumentResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    knowledge_base_id: str = Form(...),
    db: aiosqlite.Connection = Depends(get_db)
):
    """上传文档"""
    # 验证知识库存在
    kb = await KnowledgeBaseDB.get_by_id(db, knowledge_base_id)
    if not kb:
        raise HTTPException(status_code=404, detail="知识库不存在")
    
    # 验证文件类型
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"不支持的文件类型: {ext}")
    
    # 保存文件
    doc_id = str(uuid.uuid4())
    file_path = os.path.join(settings.UPLOAD_DIR, f"{doc_id}{ext}")
    
    content = await file.read()
    if len(content) > settings.MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="文件大小超过限制")
    
    with open(file_path, "wb") as f:
        f.write(content)
    
    # 创建文档记录
    size_str = format_file_size(len(content))
    result = await DocumentDB.create(
        db, doc_id, file.filename, ext, size_str, file_path, knowledge_base_id
    )
    
    # 后台处理文档
    background_tasks.add_task(process_document, doc_id, file_path, file.filename, knowledge_base_id)
    
    return DocumentResponse(
        id=result["id"],
        name=result["name"],
        file_type=result["file_type"],
        size=result["size"],
        knowledge_base_id=result["knowledge_base_id"],
        knowledge_base_name=kb["name"],
        status=result["status"],
        progress=result["progress"],
        uploaded_at=result["uploaded_at"]
    )


@router.get("/{doc_id}/preview")
async def preview_document(doc_id: str, db: aiosqlite.Connection = Depends(get_db)):
    """预览文档内容"""
    doc = await DocumentDB.get_by_id(db, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")

    if not os.path.exists(doc["file_path"]):
        raise HTTPException(status_code=404, detail="文件不存在")

    try:
        # 使用文档解析器获取内容
        documents = document_parser.parse(doc["file_path"], doc["name"])
        content = documents[0].page_content if documents else ""

        # 限制返回内容长度，避免过大
        max_length = 50000
        if len(content) > max_length:
            content = content[:max_length] + "\n\n... (内容过长，已截断)"

        return {
            "name": doc["name"],
            "content": content,
            "file_type": doc["file_type"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"解析文档失败: {str(e)}")


@router.delete("/{doc_id}")
async def delete_document(doc_id: str, db: aiosqlite.Connection = Depends(get_db)):
    """删除文档"""
    doc = await DocumentDB.delete(db, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")

    # 删除向量
    vector_store_service.delete_document(doc["knowledge_base_id"], doc_id)

    # 删除文件
    if os.path.exists(doc["file_path"]):
        os.remove(doc["file_path"])

    # 更新知识库文档数量
    kb = await KnowledgeBaseDB.get_by_id(db, doc["knowledge_base_id"])
    if kb and kb["document_count"] > 0:
        await KnowledgeBaseDB.update(db, doc["knowledge_base_id"], document_count=kb["document_count"] - 1)

    return {"message": "删除成功"}

