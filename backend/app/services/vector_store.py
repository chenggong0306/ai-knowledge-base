from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from typing import List, Tuple, Optional, Dict
from loguru import logger
from rank_bm25 import BM25Okapi
import jieba
import pickle
import os
from ..config import settings
from .llm_service import llm_service


class VectorStoreService:
    """向量存储服务 - 支持混合检索（向量 + BM25）"""

    def __init__(self):
        self._stores: dict = {}  # 每个知识库一个向量存储
        self._bm25_indexes: Dict[str, dict] = {}  # BM25索引缓存
        self._text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            separators=["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""]
        )

    def _tokenize(self, text: str) -> List[str]:
        """中文分词"""
        return list(jieba.cut(text))

    def _get_bm25_path(self, knowledge_base_id: str) -> str:
        """获取BM25索引路径"""
        return os.path.join(settings.CHROMA_PERSIST_DIR, knowledge_base_id, "bm25_index.pkl")
    
    def _get_collection_path(self, knowledge_base_id: str) -> str:
        """获取知识库的向量存储路径"""
        return os.path.join(settings.CHROMA_PERSIST_DIR, knowledge_base_id)
    
    def get_store(self, knowledge_base_id: str) -> Chroma:
        """获取或创建知识库的向量存储"""
        if knowledge_base_id not in self._stores:
            persist_dir = self._get_collection_path(knowledge_base_id)
            os.makedirs(persist_dir, exist_ok=True)
            
            self._stores[knowledge_base_id] = Chroma(
                collection_name=knowledge_base_id,
                embedding_function=llm_service.get_embeddings(),
                persist_directory=persist_dir,
            )
        return self._stores[knowledge_base_id]
    
    def _load_bm25_index(self, knowledge_base_id: str) -> Optional[dict]:
        """加载BM25索引"""
        if knowledge_base_id in self._bm25_indexes:
            return self._bm25_indexes[knowledge_base_id]

        bm25_path = self._get_bm25_path(knowledge_base_id)
        if os.path.exists(bm25_path):
            try:
                with open(bm25_path, 'rb') as f:
                    data = pickle.load(f)
                    self._bm25_indexes[knowledge_base_id] = data
                    return data
            except Exception as e:
                logger.error(f"加载BM25索引失败: {e}")
        return None

    def _save_bm25_index(self, knowledge_base_id: str, data: dict):
        """保存BM25索引"""
        bm25_path = self._get_bm25_path(knowledge_base_id)
        os.makedirs(os.path.dirname(bm25_path), exist_ok=True)
        with open(bm25_path, 'wb') as f:
            pickle.dump(data, f)
        self._bm25_indexes[knowledge_base_id] = data

    def _rebuild_bm25_index(self, knowledge_base_id: str):
        """重建BM25索引（从Chroma中获取所有文档）"""
        store = self.get_store(knowledge_base_id)
        # 获取所有文档
        all_docs = store.get()
        if not all_docs or not all_docs.get('documents'):
            return

        documents = all_docs['documents']
        metadatas = all_docs.get('metadatas', [{}] * len(documents))
        ids = all_docs.get('ids', [])

        # 分词
        tokenized_docs = [self._tokenize(doc) for doc in documents]
        bm25 = BM25Okapi(tokenized_docs)

        data = {
            'bm25': bm25,
            'documents': documents,
            'metadatas': metadatas,
            'ids': ids,
            'tokenized_docs': tokenized_docs
        }
        self._save_bm25_index(knowledge_base_id, data)
        logger.info(f"BM25索引重建完成，共 {len(documents)} 个文档")

    def add_documents(
        self,
        knowledge_base_id: str,
        documents: List[Document],
        doc_id: str,
        batch_size: int = 32
    ) -> int:
        """添加文档到向量存储"""
        store = self.get_store(knowledge_base_id)

        # 分割文档
        chunks = self._text_splitter.split_documents(documents)

        # 为每个chunk添加元数据
        for i, chunk in enumerate(chunks):
            chunk.metadata["doc_id"] = doc_id
            chunk.metadata["chunk_index"] = i

        # 分批添加到向量存储
        if chunks:
            total_chunks = len(chunks)
            for i in range(0, total_chunks, batch_size):
                batch = chunks[i:i + batch_size]
                store.add_documents(batch)
                logger.info(f"已处理 {min(i + batch_size, total_chunks)}/{total_chunks} 个文本块")

            # 重建BM25索引
            self._rebuild_bm25_index(knowledge_base_id)

        return len(chunks)
    
    def _bm25_search(
        self,
        knowledge_base_id: str,
        query: str,
        top_k: int,
        document_id: str = None
    ) -> List[Tuple[str, float, dict, str]]:
        """BM25关键词检索，返回 (content, score, metadata, doc_id) 列表"""
        bm25_data = self._load_bm25_index(knowledge_base_id)
        if not bm25_data:
            logger.warning("BM25索引不存在，尝试重建...")
            self._rebuild_bm25_index(knowledge_base_id)
            bm25_data = self._load_bm25_index(knowledge_base_id)
            if not bm25_data:
                return []

        bm25 = bm25_data['bm25']
        documents = bm25_data['documents']
        metadatas = bm25_data['metadatas']

        # 分词查询
        tokenized_query = self._tokenize(query)
        scores = bm25.get_scores(tokenized_query)

        # 获取top_k结果
        results = []
        for idx, score in enumerate(scores):
            if score > 0:
                meta = metadatas[idx] if idx < len(metadatas) else {}
                doc_doc_id = meta.get('doc_id', '')
                # 如果指定了文档ID，过滤掉不匹配的
                if document_id and doc_doc_id != document_id:
                    continue
                results.append((documents[idx], score, meta, doc_doc_id))

        # 按分数排序，取top_k
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]

    def _rrf_fusion(
        self,
        vector_results: List[Tuple[Document, float]],
        bm25_results: List[Tuple[str, float, dict, str]],
        k: int = 60
    ) -> List[Tuple[Document, float]]:
        """RRF (Reciprocal Rank Fusion) 合并两个结果集"""
        doc_scores: Dict[str, float] = {}
        doc_map: Dict[str, Document] = {}

        # 向量检索结果
        for rank, (doc, score) in enumerate(vector_results):
            doc_key = doc.page_content[:100]  # 用内容前100字符作为key
            rrf_score = 1.0 / (k + rank + 1)
            doc_scores[doc_key] = doc_scores.get(doc_key, 0) + rrf_score
            doc_map[doc_key] = doc

        # BM25检索结果
        for rank, (content, score, meta, doc_id) in enumerate(bm25_results):
            doc_key = content[:100]
            rrf_score = 1.0 / (k + rank + 1)
            doc_scores[doc_key] = doc_scores.get(doc_key, 0) + rrf_score
            if doc_key not in doc_map:
                doc_map[doc_key] = Document(page_content=content, metadata=meta)

        # 按RRF分数排序
        sorted_results = sorted(doc_scores.items(), key=lambda x: x[1], reverse=True)
        return [(doc_map[key], score) for key, score in sorted_results]

    def search(
        self,
        knowledge_base_id: str,
        query: str,
        top_k: int = None,
        score_threshold: float = None,
        document_id: str = None
    ) -> Tuple[List[Tuple[Document, float]], int]:
        """混合检索：向量 + BM25

        Returns:
            Tuple[List[Tuple[Document, float]], int]: (检索结果列表, BM25匹配数量)
        """
        store = self.get_store(knowledge_base_id)
        top_k = top_k or settings.TOP_K
        score_threshold = score_threshold or settings.SCORE_THRESHOLD

        # 构建过滤条件
        filter_dict = None
        if document_id:
            filter_dict = {"doc_id": document_id}

        # 1. 向量检索
        vector_results = store.similarity_search_with_relevance_scores(
            query,
            k=top_k * 2,  # 多取一些用于融合
            filter=filter_dict
        )
        logger.info(f"向量检索结果数量: {len(vector_results)}")

        # 2. BM25检索
        bm25_results = self._bm25_search(knowledge_base_id, query, top_k * 2, document_id)
        bm25_count = len(bm25_results)
        logger.info(f"BM25检索结果数量: {bm25_count}")

        # 3. RRF融合
        fused_results = self._rrf_fusion(vector_results, bm25_results)
        logger.info(f"融合后结果数量: {len(fused_results)}")

        # 打印融合结果
        for doc, score in fused_results[:top_k]:
            logger.debug(f"RRF分数: {score:.4f}, 来源: {doc.metadata.get('source', 'unknown')}, 内容: {doc.page_content[:50]}...")

        # 返回top_k结果和BM25匹配数量
        return fused_results[:top_k], bm25_count
    
    def delete_document(self, knowledge_base_id: str, doc_id: str) -> bool:
        """从向量存储中删除文档"""
        store = self.get_store(knowledge_base_id)

        try:
            store._collection.delete(where={"doc_id": doc_id})
            # 重建BM25索引
            self._rebuild_bm25_index(knowledge_base_id)
            return True
        except Exception as e:
            logger.error(f"删除文档向量失败: {e}")
            return False
    
    def delete_knowledge_base(self, knowledge_base_id: str) -> bool:
        """删除整个知识库的向量存储"""
        try:
            if knowledge_base_id in self._stores:
                del self._stores[knowledge_base_id]
            if knowledge_base_id in self._bm25_indexes:
                del self._bm25_indexes[knowledge_base_id]

            # 删除持久化目录
            persist_dir = self._get_collection_path(knowledge_base_id)
            if os.path.exists(persist_dir):
                import shutil
                shutil.rmtree(persist_dir)
            return True
        except Exception as e:
            logger.error(f"删除知识库向量存储失败: {e}")
            return False


# 全局向量存储服务实例
vector_store_service = VectorStoreService()

