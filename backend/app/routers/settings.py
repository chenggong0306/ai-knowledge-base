from fastapi import APIRouter
from ..models.schemas import SystemConfigUpdate, SystemConfigResponse
from ..config import settings

router = APIRouter(prefix="/api/settings", tags=["系统设置"])

# 运行时配置存储
runtime_config = {
    "llm_model": settings.LLM_MODEL,
    "temperature": settings.LLM_TEMPERATURE,
    "max_tokens": settings.LLM_MAX_TOKENS,
    "top_k": settings.TOP_K,
    "score_threshold": settings.SCORE_THRESHOLD,
    "system_prompt": "你是一个专业的企业知识库助手。请根据提供的上下文信息回答用户的问题。如果上下文中没有相关信息，请诚实地说明你不确定，不要编造答案。"
}


@router.get("", response_model=SystemConfigResponse)
async def get_settings():
    """获取系统设置"""
    return SystemConfigResponse(**runtime_config)


@router.put("", response_model=SystemConfigResponse)
async def update_settings(config: SystemConfigUpdate):
    """更新系统设置"""
    update_data = config.model_dump(exclude_unset=True)
    
    for key, value in update_data.items():
        if value is not None:
            runtime_config[key] = value
    
    return SystemConfigResponse(**runtime_config)

