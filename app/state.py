"""会话状态 Schema：一次对话的全部字段集中在此，接入层不感知领域细节。"""

from typing import Any, TypedDict

DOMAIN_INTENTS = ("knowledge", "order", "logistics", "after_sale")
INTENTS = (*DOMAIN_INTENTS, "human_transfer", "clarify")
URGENCIES = ("low", "normal", "high")


class ChatState(TypedDict, total=False):
    messages: list[dict[str, str]]
    session_id: str
    user_id: str
    intent: str | None
    urgency: str
    resolved_query: str
    missing_slots: list[str]
    slots: dict[str, str]
    clarify_turns: int
    cards: list[dict[str, Any]]
    citations: list[dict[str, Any]]
    pending_approval: dict[str, Any] | None
    handoff: dict[str, Any] | None
    handoff_reason: str | None
    fast_path: str | None
    routed_to: str | None
    reply: str
    cache: dict[str, dict[str, Any]]
    summary: str
    turn_count: int
    errors: list[str]
