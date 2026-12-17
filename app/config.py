"""运行配置：全部从环境变量读取，缺项或非法值一律回退到本地兜底默认值。"""

import os
from dataclasses import dataclass

LOCAL_MODE = "local"
PRODUCTION_MODE = "production"
ALLOWED_MODES = (LOCAL_MODE, PRODUCTION_MODE)


def _env(name: str, default: str) -> str:
    value = os.environ.get(name, "").strip()
    return value or default


@dataclass(frozen=True)
class Settings:
    mode: str = LOCAL_MODE
    llm_provider: str = "stub"

    @classmethod
    def from_env(cls) -> "Settings":
        mode = _env("SERVICE_MODE", LOCAL_MODE)
        if mode not in ALLOWED_MODES:
            mode = LOCAL_MODE
        return cls(mode=mode, llm_provider=_env("LLM_PROVIDER", "stub"))
