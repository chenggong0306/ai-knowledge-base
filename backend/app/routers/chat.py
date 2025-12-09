from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
import aiosqlite
from ..models.schemas import ChatRequest
from ..models.database import get_db, KnowledgeBaseDB
from ..services.rag_service import rag_service

router = APIRouter(prefix="/api/chat", tags=["智能问答"])


@router.post("")
async def chat(request: ChatRequest, db: aiosqlite.Connection = Depends(get_db)):
    """基于知识库的智能问答 - 流式输出"""

    # 验证知识库存在
    kb = await KnowledgeBaseDB.get_by_id(db, request.knowledge_base_id)
    if not kb:
        raise HTTPException(status_code=404, detail="知识库不存在")

    # 返回SSE流式响应
    return StreamingResponse(
        rag_service.chat_stream(
            message=request.message,
            knowledge_base_id=request.knowledge_base_id,
            history=request.history,
            document_id=request.document_id  # 传递文档ID过滤
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )

