"""结构化卡片：领域 Agent 的结构化输出，校验通过才写入会话状态。"""

from pydantic import BaseModel, Field


class OrderCard(BaseModel):
    type: str = "order"
    order_no: str = Field(min_length=1)
    product: str = Field(min_length=1)
    amount: float = Field(ge=0)
    status: str = Field(min_length=1)
    created_at: str = Field(min_length=1)
