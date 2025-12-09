from typing import List, Dict, Optional, AsyncGenerator, Tuple
from loguru import logger
from ..models.schemas import Source
from .llm_service import llm_service
from .vector_store import vector_store_service


class RAGService:
    """RAG检索增强生成服务"""

    def _retrieve_and_build_context(
        self,
        message: str,
        knowledge_base_id: str,
        top_k: int = None,
        score_threshold: float = None,
        document_id: str = None
    ) -> Tuple[str, List[Source]]:
        """检索文档并构建上下文"""
        # 1. 检索相关文档
        logger.info(f"检索参数: kb={knowledge_base_id}, query={message[:50]}, doc_id={document_id}")
        search_results, bm25_count = vector_store_service.search(
            knowledge_base_id=knowledge_base_id,
            query=message,
            top_k=top_k,
            score_threshold=score_threshold,
            document_id=document_id
        )
        logger.info(f"检索结果数量: {len(search_results)}, BM25匹配数: {bm25_count}")

        # 2. 判断检索质量
        # 如果BM25没有匹配结果，说明用户查询不包含知识库中的关键词，可能是闲聊
        # 这比使用RRF分数阈值更准确，因为"你好"等闲聊BM25结果为0
        if bm25_count == 0:
            logger.info(f"BM25无匹配结果，判断为闲聊，跳过检索结果")
            search_results = []

        # 3. 构建上下文（带编号，让LLM知道每个来源对应的编号）
        context_parts = []
        sources = []

        for idx, (doc, score) in enumerate(search_results, 1):
            source_name = doc.metadata.get("source", "未知来源")
            # 在上下文中明确标注编号和来源
            context_parts.append(f"[参考资料{idx}] 来源: {source_name}\n{doc.page_content}")
            sources.append(Source(
                content=doc.page_content,  # 展示完整内容
                source=source_name,
                score=round(score, 3)
            ))

        context = "\n\n---\n\n".join(context_parts) if context_parts else ""
        return context, sources

    async def chat_stream(
        self,
        message: str,
        knowledge_base_id: str,
        history: List[Dict] = None,
        top_k: int = None,
        score_threshold: float = None,
        system_prompt: str = None,
        document_id: str = None  # 新增：支持只检索特定文档
    ) -> AsyncGenerator[str, None]:
        """基于知识库的问答 - 流式输出"""
        import json

        # 检索文档并构建上下文
        context, sources = self._retrieve_and_build_context(
            message, knowledge_base_id, top_k, score_threshold, document_id
        )

        # 判断是否使用了知识库上下文
        used_context = bool(context)

        # 先流式输出回答内容
        if not context:
            # 没有检索到相关内容，使用通用助手模式回答
            async for chunk in llm_service.chat_stream(
                message=message,
                context="",
                history=history,
                system_prompt="你是一个友好的企业知识库助手。请直接回答用户的问题。如果是打招呼或闲聊，请友好地回应。"
            ):
                yield f"data: {json.dumps({'type': 'content', 'data': chunk}, ensure_ascii=False)}\n\n"
        else:
            # 有检索结果，基于上下文回答，并在提示词中要求添加引用标记
            rag_system_prompt = system_prompt or """你是一个专业的企业知识库助手。请根据提供的上下文信息回答用户的问题。
如果上下文中没有相关信息，请诚实地说明你不确定，不要编造答案。
回答时请简洁明了，必要时可以分点说明。
重要：在引用参考资料时，请在相关句子末尾用[1]、[2]等标记标注引用来源，数字对应参考资料的顺序。"""
            async for chunk in llm_service.chat_stream(
                message=message,
                context=context,
                history=history,
                system_prompt=rag_system_prompt
            ):
                yield f"data: {json.dumps({'type': 'content', 'data': chunk}, ensure_ascii=False)}\n\n"

        # 只有使用了上下文时才返回sources溯源信息
        if used_context and sources:
            sources_data = [s.model_dump() for s in sources]
            yield f"data: {json.dumps({'type': 'sources', 'data': sources_data}, ensure_ascii=False)}\n\n"

        # 发送结束标记
        yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"


# 全局RAG服务实例
rag_service = RAGService()

