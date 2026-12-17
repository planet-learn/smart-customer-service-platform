"""编排层节点：规则前置 → 路由 → 澄清 / 领域 Agent → 统一出口。"""

import logging

from app.agents import after_sale_agent, knowledge_agent, logistics_agent, order_agent
from app.llm.base import LLMClient
from app.routing.prefilter import prefilter
from app.routing.resolution import ORDER_SCOPED_INTENTS, inherit_intent, resolve_query
from app.routing.router import decide
from app.routing.slots import SLOT_LABELS, extract_slots, missing_slots
from app.state import ChatState
from app.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

MAX_CLARIFY_TURNS = 3

GREETING_REPLY = "你好，我是智能客服助手。可以帮你查订单、查物流、问政策或转人工。"
HANDOFF_REPLY = "已为你转接人工客服，请稍候。"
UNCLEAR_REPLY = "我没能准确理解你的问题，可以再说具体一点吗？"
PLACEHOLDER_REPLIES = {
    "order": "已识别为订单查询。订单详情能力正在接入中，请稍候。",
    "logistics": "已识别为物流查询。物流轨迹能力正在接入中，请稍候。",
    "knowledge": "已识别为政策咨询。知识库检索能力正在接入中，请稍候。",
    "after_sale": "已识别为售后申请。售后处理能力正在接入中，请稍候。",
}


def last_user_message(state: ChatState) -> str:
    for item in reversed(state.get("messages", [])):
        if item.get("role") == "user":
            return item.get("content", "")
    return ""


def build_nodes(llm: LLMClient, tools: ToolRegistry) -> dict:
    async def prefilter_node(state: ChatState) -> dict:
        fast_path = prefilter(last_user_message(state))
        if fast_path == "greeting":
            return {
                "fast_path": "greeting",
                "intent": None,
                "missing_slots": [],
                "clarify_turns": 0,
                "reply": GREETING_REPLY,
            }
        if fast_path in ("user_request", "high_risk"):
            return {
                "fast_path": "handoff",
                "intent": "human_transfer",
                "handoff": {"reason": fast_path, "message": HANDOFF_REPLY},
                "handoff_reason": fast_path,
                "missing_slots": [],
                "clarify_turns": 0,
                "reply": HANDOFF_REPLY,
            }
        return {"fast_path": None, "handoff": None, "handoff_reason": None}

    async def route_node(state: ChatState) -> dict:
        message = last_user_message(state)
        history = state.get("messages", [])[:-1]
        fresh_slots = extract_slots(message)
        merged_slots = {**state.get("slots", {}), **fresh_slots}
        decision, errors = await decide(llm, message, history, merged_slots, state.get("summary", ""))
        if decision.intent == "clarify":
            inherited = inherit_intent(state.get("intent"), message, fresh_slots)
            if inherited:
                decision = decision.model_copy(update={"intent": inherited})
                logger.info("intent_inherited %s", inherited)
        resolved_query = decision.resolved_query or message
        if decision.intent in ORDER_SCOPED_INTENTS:
            resolved_query = resolve_query(message, decision.intent, merged_slots)
        missing = missing_slots(decision.intent, merged_slots)
        logger.info("route_decision %s", decision.model_dump_json())
        return {
            "intent": decision.intent,
            "urgency": decision.urgency,
            "resolved_query": resolved_query,
            "missing_slots": missing,
            "slots": merged_slots,
            "clarify_turns": state.get("clarify_turns", 0) if missing else 0,
            "errors": [*state.get("errors", []), *errors],
            "routed_to": None,
            "handoff": None,
            "handoff_reason": None,
        }

    async def clarify_node(state: ChatState) -> dict:
        turns = state.get("clarify_turns", 0) + 1
        if turns > MAX_CLARIFY_TURNS:
            return {
                "clarify_turns": turns,
                "intent": "human_transfer",
                "handoff": {"reason": "clarify_limit", "message": HANDOFF_REPLY},
                "handoff_reason": "clarify_limit",
                "reply": HANDOFF_REPLY,
                "routed_to": None,
            }
        pending = state.get("missing_slots") or []
        if pending:
            label = SLOT_LABELS.get(pending[0], pending[0])
            reply = f"请提供{label}，方便我继续处理。"
        else:
            reply = UNCLEAR_REPLY
        return {"clarify_turns": turns, "reply": reply, "routed_to": None}

    async def agent_node(state: ChatState) -> dict:
        intent = state.get("intent")
        if intent == "human_transfer":
            return {
                "routed_to": None,
                "handoff": {"reason": "router", "message": HANDOFF_REPLY},
                "handoff_reason": "router",
                "reply": HANDOFF_REPLY,
                "cards": [],
            }
        if intent == "order":
            result = await order_agent.answer(tools, state.get("slots", {}))
            return {
                "routed_to": intent,
                "reply": result["reply"],
                "cards": result["cards"],
                "errors": [*state.get("errors", []), *result["errors"]],
            }
        if intent == "logistics":
            result = await logistics_agent.answer(tools, state.get("slots", {}), state.get("cache", {}))
            return {
                "routed_to": intent,
                "reply": result["reply"],
                "cards": result["cards"],
                "errors": [*state.get("errors", []), *result["errors"]],
                "cache": result["cache"],
            }
        if intent == "knowledge":
            query = state.get("resolved_query") or last_user_message(state)
            result = await knowledge_agent.answer(tools, query)
            return {
                "routed_to": intent,
                "reply": result["reply"],
                "cards": [],
                "citations": result["citations"],
                "errors": [*state.get("errors", []), *result["errors"]],
            }
        if intent == "after_sale":
            query = state.get("resolved_query") or last_user_message(state)
            result = await after_sale_agent.answer(tools, state.get("slots", {}), query)
            return {
                "routed_to": intent,
                "reply": result["reply"],
                "cards": result["cards"],
                "citations": result["citations"],
                "errors": [*state.get("errors", []), *result["errors"]],
            }
        return {
            "routed_to": intent,
            "reply": PLACEHOLDER_REPLIES.get(intent, UNCLEAR_REPLY),
            "cards": [],
        }

    async def respond_node(state: ChatState) -> dict:
        reply = state.get("reply", "")
        return {
            "messages": [*state.get("messages", []), {"role": "assistant", "content": reply}],
            "turn_count": state.get("turn_count", 0) + 1,
        }

    return {
        "prefilter": prefilter_node,
        "route": route_node,
        "clarify": clarify_node,
        "agent": agent_node,
        "respond": respond_node,
    }


def after_prefilter(state: ChatState) -> str:
    return "respond" if state.get("fast_path") else "route"


def after_route(state: ChatState) -> str:
    if state.get("missing_slots") or state.get("intent") == "clarify":
        return "clarify"
    return "agent"
