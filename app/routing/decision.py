"""路由决策的结构化输出：解析失败宁可澄清，也不猜。"""

from typing import Literal

from pydantic import BaseModel, Field


class RouteDecision(BaseModel):
    intent: Literal[
        "knowledge", "order", "logistics", "after_sale", "human_transfer", "clarify"
    ]
    urgency: Literal["low", "normal", "high"] = "normal"
    resolved_query: str = ""
    missing_slots: list[str] = Field(default_factory=list)
    high_risk: bool = False
    reason: str = ""
