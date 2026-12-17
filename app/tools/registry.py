"""MCP 风格工具注册器：注册契约 + 参数 Schema 校验 + 统一错误分类。"""

from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from app.tools.errors import ToolError

INVALID_ARGS = "invalid_args"
NOT_FOUND = "not_found"
SYSTEM_ERROR = "system"


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[..., Awaitable[Any]]


class ToolRegistry:
    def __init__(self) -> None:
        self._specs: dict[str, ToolSpec] = {}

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
        validate_arguments(spec.parameters, kwargs)
        try:
            return await spec.handler(**kwargs)
        except ToolError:
            raise
        except Exception as exc:  # 工具内部异常一律归为系统错误，避免泄漏给用户
            raise ToolError(SYSTEM_ERROR, f"{name} 执行失败：{exc}") from exc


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
