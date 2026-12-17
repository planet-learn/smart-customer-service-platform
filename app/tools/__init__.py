"""工具层装配：所有领域工具在此注册，Agent 只通过目录访问。"""

from app.tools.after_sale import register_after_sale_tools
from app.tools.approvals import register_approval_tools
from app.tools.knowledge import register_knowledge_tools
from app.tools.logistics import register_logistics_tools
from app.tools.orders import register_order_tools
from app.tools.registry import ToolRegistry


def build_registry(deps) -> ToolRegistry:
    registry = ToolRegistry(metrics=deps.metrics)
    register_order_tools(registry, deps.orders)
    register_logistics_tools(registry, deps.logistics)
    register_knowledge_tools(registry, deps.knowledge)
    register_after_sale_tools(registry, deps.after_sale, deps.knowledge)
    register_approval_tools(registry, deps.approvals)
    return registry
