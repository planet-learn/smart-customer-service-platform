"""LLM 装配：默认 stub，配置了 OpenAI 兼容接口时按 .env 切换。"""

import logging

from app.config import Settings
from app.llm.base import LLMClient
from app.llm.openai_compat import OpenAICompatLLM
from app.llm.stub import StubLLM

logger = logging.getLogger(__name__)


def build_llm(settings: Settings) -> LLMClient:
    if settings.llm_provider == "openai" and settings.llm_api_key:
        logger.info("llm_provider=openai model=%s", settings.llm_model)
        return OpenAICompatLLM(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=settings.llm_model,
        )
    return StubLLM()
