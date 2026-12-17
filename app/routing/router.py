"""路由节点：结构化输出 + 解析失败修复重试一次。"""

import json
import re

from app.llm.base import LLMClient
from app.routing.decision import RouteDecision

ROUTER_SYSTEM = (
    "你是电商客服的意图路由器，只输出 JSON，不要解释。字段："
    "intent（knowledge|order|logistics|after_sale|human_transfer|clarify）、"
    "urgency（low|normal|high）、resolved_query（指代消解后的可执行查询）、"
    "missing_slots（数组）、high_risk（布尔）、reason（字符串）。"
)

REPAIR_HINT = "\n\n上一次输出无法解析，请只返回合法 JSON。"
_JSON_BLOCK = re.compile(r"\{.*\}", re.DOTALL)


def build_prompt(
    message: str, history: list[dict[str, str]], slots: dict[str, str], summary: str = ""
) -> str:
    recent = "\n".join(f"{item['role']}: {item['content']}" for item in history[-4:])
    header = f"会话摘要：{summary}\n\n" if summary else ""
    return (
        f"{header}"
        f"最近对话：\n{recent or '（无）'}\n\n"
        f"已收集槽位：{json.dumps(slots, ensure_ascii=False)}\n\n"
        f"用户最新消息：{message}"
    )


async def decide(
    llm: LLMClient,
    message: str,
    history: list[dict[str, str]],
    slots: dict[str, str],
    summary: str = "",
) -> tuple[RouteDecision, list[str]]:
    prompt = build_prompt(message, history, slots, summary)
    errors: list[str] = []
    for attempt in range(1, 3):
        raw = await llm.complete(prompt if attempt == 1 else prompt + REPAIR_HINT, system=ROUTER_SYSTEM)
        decision = parse_decision(raw)
        if decision is not None:
            return decision, errors
        errors.append(f"route_parse_failed_attempt_{attempt}")
    return RouteDecision(intent="clarify", reason="路由输出无法解析"), errors


def parse_decision(raw: str) -> RouteDecision | None:
    match = _JSON_BLOCK.search(raw or "")
    if not match:
        return None
    try:
        return RouteDecision.model_validate_json(match.group(0))
    except ValueError:
        return None
