"""售后域 Agent：只判定资格与结论，不执行任何资金动作。"""

from pydantic import ValidationError

from app.cards import AfterSaleCard
from app.repositories.after_sale import NO_RECORD_STATUS, AfterSaleRecord
from app.tools.errors import ToolError
from app.tools.registry import INVALID_ARGS, NOT_FOUND, ToolRegistry

KIND_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("refund", ("退款", "退货")),
    ("reship", ("补发", "换货")),
    ("compensation", ("赔付",)),
)
KIND_LABELS = {"refund": "退款", "reship": "补发", "compensation": "赔付"}
ACTION_MARKERS = ("申请", "我要", "帮我", "办理", "提交", "马上", "立刻")
POLICY_MISSING_REPLY = "知识库里暂时没有该售后事项的政策依据，可以回复「转人工」，我帮你转接人工客服确认。"
SYSTEM_ERROR_REPLY = "售后系统繁忙，请稍后再试，或回复「转人工」由人工客服处理。"
INVALID_ARGS_REPLY = "请提供订单号，我帮你查售后进度。"


def detect_kind(query: str) -> str:
    for kind, words in KIND_RULES:
        if any(word in query for word in words):
            return kind
    return ""


def is_action_request(query: str, kind: str) -> bool:
    """带动作意图的售后请求一律走审批，查询进度类不挂起。"""
    return bool(kind) and any(marker in query for marker in ACTION_MARKERS)


async def answer(registry: ToolRegistry, slots: dict[str, str], query: str, session_id: str = "") -> dict:
    order_no = slots.get("order_no", "")
    kind = detect_kind(query)
    try:
        policy = await registry.call("get_after_sale_policy", topic=kind or "after_sale")
        record = await registry.call("query_after_sale", order_no=order_no)
    except ToolError as exc:
        if exc.kind == INVALID_ARGS:
            return {"reply": INVALID_ARGS_REPLY, "cards": [], "citations": [], "errors": [f"tool_invalid_args:{exc}"]}
        return {"reply": SYSTEM_ERROR_REPLY, "cards": [], "citations": [], "errors": [f"tool_system_error:{exc}"]}

    if not policy["found"]:
        return {"reply": POLICY_MISSING_REPLY, "cards": [], "citations": [], "errors": []}

    citations = [
        {
            "doc_id": clause["doc_id"],
            "title": clause["title"],
            "chunk_id": clause["chunk_id"],
            "snippet": clause["clause"],
            "score": clause["score"],
        }
        for clause in policy["clauses"]
    ]
    if is_action_request(query, kind):
        return await submit_approval(registry, order_no, kind, query, session_id, slots, citations)

    card, errors = build_card(order_no, record, kind, policy)
    if card is None:
        return {
            "reply": fallback_text(order_no, record),
            "cards": [],
            "citations": citations,
            "errors": [*errors, "after_sale_card_fallback_text"],
        }
    return {"reply": card_text(card), "cards": [card.model_dump()], "citations": citations, "errors": errors}


async def submit_approval(
    registry: ToolRegistry,
    order_no: str,
    kind: str,
    query: str,
    session_id: str,
    slots: dict[str, str],
    citations: list[dict],
) -> dict:
    """资金/履约动作：只创建审批单并挂起，不在这里执行任何资金动作。"""
    amount = 0.0
    try:
        amount = await order_amount(registry, order_no)
        approval = await registry.call(
            "create_approval",
            kind=kind,
            order_no=order_no,
            amount=amount,
            reason=query,
            session_id=session_id,
            intent="after_sale",
            slots=slots,
        )
    except ToolError as exc:
        return {"reply": SYSTEM_ERROR_REPLY, "cards": [], "citations": citations, "errors": [f"tool_system_error:{exc}"]}
    label = KIND_LABELS.get(kind, "售后")
    return {
        "reply": f"已为你提交{label}申请，审批单号 {approval['id']}，需要人工审核后才会执行，请稍候。",
        "cards": [],
        "citations": citations,
        "pending_approval": approval,
        "errors": [],
    }


async def order_amount(registry: ToolRegistry, order_no: str) -> float:
    try:
        order = await registry.call("query_order", order_no=order_no)
    except ToolError as exc:
        if exc.kind == NOT_FOUND:
            return 0.0
        raise
    return float(order.amount)


def build_card(
    order_no: str, record: AfterSaleRecord | None, kind: str, policy: dict
) -> tuple[AfterSaleCard | None, list[str]]:
    """结论卡片校验失败纠错重试一次，仍失败由调用方降级为纯文本。"""
    label = KIND_LABELS.get(kind or (record.kind if record else ""), "售后")
    basis = policy["clauses"][0]
    payload = {
        "order_no": order_no,
        "kind": label,
        "status": record.status if record else NO_RECORD_STATUS,
        "conclusion": conclusion_text(order_no, label, record),
        "policy_basis": {"title": basis["title"], "clause": basis["clause"]},
        "next_step": next_step_text(label, record),
    }
    errors: list[str] = []
    for attempt in (1, 2):
        try:
            return AfterSaleCard.model_validate(payload), errors
        except ValidationError:
            errors.append(f"after_sale_card_invalid_attempt_{attempt}")
    return None, errors


def conclusion_text(order_no: str, label: str, record: AfterSaleRecord | None) -> str:
    if record is None:
        return f"订单 {order_no} 暂无{label}售后单，系统不会自动执行任何资金动作。"
    return f"订单 {order_no} 的{label}申请当前状态「{record.status}」，已进入人工审核流程。"


def next_step_text(label: str, record: AfterSaleRecord | None) -> str:
    if record is None:
        return f"如需提交{label}申请，回复「转人工」由人工客服审核处理。"
    return "如需催办或补充凭证，可以回复「转人工」由人工客服跟进。"


def card_text(card: AfterSaleCard) -> str:
    return f"{card.conclusion}{card.next_step}依据《{card.policy_basis.title}》：{card.policy_basis.clause}"


def fallback_text(order_no: str, record: AfterSaleRecord | None) -> str:
    status = record.status if record else NO_RECORD_STATUS
    return f"订单 {order_no} 的售后状态为「{status}」，详情暂时无法完整展示，请稍后再试或回复「转人工」。"
