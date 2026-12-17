"""槽位抽取与缺参判定。"""

import re

ORDER_NO_PATTERN = re.compile(r"[A-Za-z]{1,3}\d{4,}")
PHONE_PATTERN = re.compile(r"1\d{10}")

REQUIRED_SLOTS: dict[str, tuple[str, ...]] = {
    "order": ("order_no",),
    "logistics": ("order_no",),
    "after_sale": ("order_no",),
    "knowledge": (),
    "human_transfer": (),
    "clarify": (),
}

SLOT_LABELS = {"order_no": "订单号", "phone": "手机号", "amount": "金额"}


def extract_slots(message: str) -> dict[str, str]:
    slots: dict[str, str] = {}
    order_no = ORDER_NO_PATTERN.search(message)
    if order_no:
        slots["order_no"] = order_no.group(0).upper()
    phone = PHONE_PATTERN.search(message)
    if phone:
        slots["phone"] = phone.group(0)
    return slots


def missing_slots(intent: str, slots: dict[str, str]) -> list[str]:
    return [name for name in REQUIRED_SLOTS.get(intent, ()) if name not in slots]
