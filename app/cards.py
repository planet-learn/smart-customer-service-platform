"""结构化卡片：领域 Agent 的结构化输出，校验通过才写入会话状态。"""

from pydantic import BaseModel, Field


class OrderCard(BaseModel):
    type: str = "order"
    order_no: str = Field(min_length=1)
    product: str = Field(min_length=1)
    amount: float = Field(ge=0)
    status: str = Field(min_length=1)
    created_at: str = Field(min_length=1)


class PolicyBasis(BaseModel):
    title: str = Field(min_length=1)
    clause: str = Field(min_length=1)


class LogisticsNode(BaseModel):
    time: str = Field(min_length=1)
    description: str = Field(min_length=1)


class LogisticsCard(BaseModel):
    type: str = "logistics"
    order_no: str = Field(min_length=1)
    current_status: str = Field(min_length=1)
    nodes: list[LogisticsNode] = Field(min_length=1)


class AfterSaleCard(BaseModel):
    type: str = "after_sale"
    order_no: str = Field(min_length=1)
    kind: str = Field(min_length=1)
    status: str = Field(min_length=1)
    conclusion: str = Field(min_length=1)
    policy_basis: PolicyBasis
    next_step: str = Field(min_length=1)
