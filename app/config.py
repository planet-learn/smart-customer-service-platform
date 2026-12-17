"""运行配置：全部从环境变量读取，缺项或非法值一律回退到本地兜底默认值。"""

import os
from dataclasses import dataclass

LOCAL_MODE = "local"
PRODUCTION_MODE = "production"
ALLOWED_MODES = (LOCAL_MODE, PRODUCTION_MODE)


def _env(name: str, default: str) -> str:
    value = os.environ.get(name, "").strip()
    return value or default


def _env_int(name: str, default: int) -> int:
    try:
        return int(_env(name, str(default)))
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(_env(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    mode: str = LOCAL_MODE
    llm_provider: str = "stub"
    redis_url: str = ""
    postgres_dsn: str = ""
    memory_db_path: str = "var/memory.sqlite3"
    memory_window_turns: int = 10
    memory_summary_every_turns: int = 10
    memory_idle_seconds: float = 300.0
    memory_sweep_interval_seconds: float = 30.0

    @classmethod
    def from_env(cls) -> "Settings":
        mode = _env("SERVICE_MODE", LOCAL_MODE)
        if mode not in ALLOWED_MODES:
            mode = LOCAL_MODE
        return cls(
            mode=mode,
            llm_provider=_env("LLM_PROVIDER", "stub"),
            redis_url=_env("REDIS_URL", ""),
            postgres_dsn=_env("POSTGRES_DSN", ""),
            memory_db_path=_env("MEMORY_DB_PATH", "var/memory.sqlite3"),
            memory_window_turns=_env_int("MEMORY_WINDOW_TURNS", 10),
            memory_summary_every_turns=_env_int("MEMORY_SUMMARY_EVERY_TURNS", 10),
            memory_idle_seconds=_env_float("MEMORY_IDLE_SECONDS", 300.0),
            memory_sweep_interval_seconds=_env_float("MEMORY_SWEEP_INTERVAL_SECONDS", 30.0),
        )
