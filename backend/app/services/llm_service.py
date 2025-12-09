from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from typing import List, Dict, Optional, AsyncGenerator
from ..config import settings


class LLMService:
    """LLM服务 - 使用LangChain框架"""

    _instance = None
    _llm = None
    _embeddings = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def get_llm(self, temperature: float = None, max_tokens: int = None) -> ChatOpenAI:
        """获取LLM实例（使用DeepSeek）"""
        return ChatOpenAI(
            model=settings.LLM_MODEL,
            api_key=settings.DEEPSEEK_API_KEY,
            base_url=settings.DEEPSEEK_BASE_URL,
            temperature=temperature or settings.LLM_TEMPERATURE,
            max_tokens=max_tokens or settings.LLM_MAX_TOKENS,
            streaming=True,  # 启用流式输出
        )

    def get_embeddings(self) -> OpenAIEmbeddings:
        """获取Embedding模型实例（使用SiliconFlow）"""
        if self._embeddings is None:
            self._embeddings = OpenAIEmbeddings(
                model=settings.EMBEDDING_MODEL,
                api_key=settings.EMBEDDING_MODEL_API_KEY,
                base_url=settings.EMBEDDING_MODEL_BASE_URL,
            )
        return self._embeddings

    def _build_messages(
        self,
        message: str,
        context: str = "",
        history: List[Dict] = None,
        system_prompt: str = None
    ) -> List:
        """构建消息列表"""
        # 默认系统提示词
        if system_prompt is None:
            system_prompt = """你是一个专业的企业知识库助手。请根据提供的上下文信息回答用户的问题。
如果上下文中没有相关信息，请诚实地说明你不确定，不要编造答案。
回答时请简洁明了，必要时可以分点说明。"""

        # 构建提示词模板
        if context:
            system_prompt += f"\n\n参考信息：\n{context}"

        messages = [SystemMessage(content=system_prompt)]

        # 添加历史对话
        if history:
            for msg in history:
                if msg.get("role") == "user":
                    messages.append(HumanMessage(content=msg.get("content", "")))
                elif msg.get("role") == "assistant":
                    messages.append(AIMessage(content=msg.get("content", "")))

        # 添加当前消息
        messages.append(HumanMessage(content=message))

        return messages

    async def chat_stream(
        self,
        message: str,
        context: str = "",
        history: List[Dict] = None,
        system_prompt: str = None
    ) -> AsyncGenerator[str, None]:
        """与LLM对话 - 流式输出"""
        llm = self.get_llm()
        messages = self._build_messages(message, context, history, system_prompt)

        # 使用 astream 进行流式输出
        async for chunk in llm.astream(messages):
            if chunk.content:
                yield chunk.content


# 全局LLM服务实例
llm_service = LLMService()

