"""指代消解与多轮补全：把代词与省略还原成可执行的领域意图与查询。"""

from app.state import DOMAIN_INTENTS

ORDER_SCOPED_INTENTS = ("order", "logistics", "after_sale")

REFERENCE_MARKERS = (
    "它",
    "这单",
    "那单",
    "这个订单",
    "那个订单",
    "该订单",
    "上述",
    "刚才",
    "上面",
    "再确认",
    "再查",
    "到了吗",
    "到哪",
    "怎么样了",
    "什么状态",
    "什么时候到",
    "多久能到",
)


def is_followup(message: str) -> bool:
    return any(marker in message for marker in REFERENCE_MARKERS)


def inherit_intent(previous_intent: str | None, message: str, fresh_slots: dict[str, str]) -> str | None:
    """路由判不出意图时，依据上文意图补全；无法确定则返回 None 交回澄清。"""
    if previous_intent not in DOMAIN_INTENTS:
        return None
    if is_followup(message):
        return previous_intent
    if fresh_slots and previous_intent in ORDER_SCOPED_INTENTS:
        return previous_intent
    return None


def resolve_query(message: str, intent: str, slots: dict[str, str]) -> str:
    """把「它现在怎么样了」这类指代改写成带订单号的可执行查询。"""
    order_no = slots.get("order_no")
    if not order_no or intent not in ORDER_SCOPED_INTENTS or order_no in message:
        return message
    return f"订单 {order_no}：{message}"
