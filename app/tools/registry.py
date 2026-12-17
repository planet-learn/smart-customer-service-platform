"""MCP 风格工具注册器：注册契约 + 参数 Schema 校验 + 统一错误分类 + 调用可观测。"""

import logging
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Awaitable, Callable

from app.tools.errors import ToolError

INVALID_ARGS = "invalid_args"
NOT_FOUND = "not_found"
SYSTEM_ERROR = "system"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[..., Awaitable[Any]]


class ToolRegistry:
    def __init__(self, metrics=None) -> None:
        self._specs: dict[str, ToolSpec] = {}
        self._metrics = metrics

    def register(self, name: str, description: str, parameters: dict[str, Any]):
        def decorator(handler: Callable[..., Awaitable[Any]]):
            self._specs[name] = ToolSpec(name, description, parameters, handler)
            return handler

        return decorator

    def catalog(self) -> list[dict[str, Any]]:
        return [
            {"name": spec.name, "description": spec.description, "parameters": spec.parameters}
            for spec in self._specs.values()
        ]

    async def call(self, name: str, **kwargs: Any) -> Any:
        spec = self._specs.get(name)
        if spec is None:
            raise ToolError(SYSTEM_ERROR, f"未注册的工具：{name}")
        started_at = perf_counter()
        try:
            validate_arguments(spec.parameters, kwargs)
            result = await spec.handler(**kwargs)
        except ToolError as exc:
            self._observe(name, kwargs, started_at, ok=False)
            logger.warning(
                "tool_call name=%s args=%s ok=false kind=%s error=%s",
                name,
                kwargs,
                exc.kind,
                exc,
            )
            raise
        except Exception as exc:  # 工具内部异常一律归为系统错误，避免泄漏给用户
            self._observe(name, kwargs, started_at, ok=False)
            logger.exception("tool_call name=%s args=%s ok=false error=%s", name, kwargs, exc)
            raise ToolError(SYSTEM_ERROR, f"{name} 执行失败：{exc}") from exc
        duration_ms = self._observe(name, kwargs, started_at, ok=True)
        logger.info("tool_call name=%s args=%s ok=true duration_ms=%.1f", name, kwargs, duration_ms)
        return result

    def _observe(self, name: str, kwargs: dict[str, Any], started_at: float, ok: bool) -> float:
        if self._metrics is None:
            return (perf_counter() - started_at) * 1000
        return self._metrics.observe_tool(name, started_at, ok)


def validate_arguments(parameters: dict[str, Any], arguments: dict[str, Any]) -> None:
    """按 JSON Schema 子集校验：required + properties.type。"""
    missing = [name for name in parameters.get("required", []) if not arguments.get(name)]
    if missing:
        raise ToolError(INVALID_ARGS, f"缺少必需参数：{', '.join(missing)}")

    properties = parameters.get("properties", {})
    expected_types = {"string": str, "integer": int, "number": (int, float), "boolean": bool}
    for name, value in arguments.items():
        declared = properties.get(name)
        if declared is None or value is None:
            continue
        expected = expected_types.get(declared.get("type", ""))
        if expected is not None and not isinstance(value, expected):
            raise ToolError(INVALID_ARGS, f"参数 {name} 类型错误，应为 {declared['type']}")
