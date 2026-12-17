"""确定性 stub LLM：无模型 Key 时保证链路可跑、评测可复现。"""

import json
from typing import AsyncIterator

from app.llm.base import LLMClient

ROUTE_MARKER = "意图路由器"
SUMMARY_MARKER = "客服会话摘要器"
TOPIC_LABELS = {
    "knowledge": "售后政策",
    "logistics": "物流进度",
    "order": "订单信息",
    "after_sale": "售后处理",
}

# 顺序即优先级：政策类问题要先于售后动作判定
ROUTE_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("knowledge", ("多久到账", "政策", "规则", "能不能退", "可以退吗", "时效", "规定")),
    ("logistics", ("物流", "快递", "到哪", "签收", "发货", "轨迹")),
    ("order", ("订单", "查单", "买了什么")),
    ("after_sale", ("退款", "退货", "补发", "赔付", "售后", "换货")),
)


class StubLLM(LLMClient):
    name = "stub"

    async def ping(self) -> bool:
        return True

    async def complete(self, prompt: str, system: str | None = None) -> str:
        chunks = [chunk async for chunk in self.stream(prompt, system)]
        return "".join(chunks)

    async def stream(self, prompt: str, system: str | None = None) -> AsyncIterator[str]:
        for char in self._answer(prompt, system):
            yield char

    def _answer(self, prompt: str, system: str | None = None) -> str:
        if system and ROUTE_MARKER in system:
            return self._route(prompt)
        if system and SUMMARY_MARKER in system:
            return self._summarize(prompt)
        return f"（stub）已收到：{prompt}"

    def _summarize(self, prompt: str) -> str:
        user_lines = [line for line in prompt.splitlines() if line.startswith("user:")]
        text = "".join(user_lines)
        rules = dict(ROUTE_RULES)
        topics = [
            label for name, label in TOPIC_LABELS.items() if any(word in text for word in rules[name])
        ]
        return f"（stub 摘要）用户共咨询 {len(user_lines)} 次，主要关注{'、'.join(topics) or '一般咨询'}。"

    def _route(self, prompt: str) -> str:
        message = prompt.rsplit("用户最新消息：", 1)[-1].strip()
        intent = "clarify"
        for name, words in ROUTE_RULES:
            if any(word in message for word in words):
                intent = name
                break
        urgency = "high" if any(word in message for word in ("尽快", "加急", "着急")) else "normal"
        return json.dumps(
            {
                "intent": intent,
                "urgency": urgency,
                "resolved_query": message,
                "missing_slots": [],
                "high_risk": False,
                "reason": f"stub 规则命中：{intent}",
            },
            ensure_ascii=False,
        )
