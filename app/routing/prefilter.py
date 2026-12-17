"""规则前置：问候、明确转人工、高危关键词与强烈情绪先于模型判定，命中即不消耗路由调用。"""

GREETING_WORDS = ("你好", "您好", "在吗", "hi", "hello", "哈喽")
HANDOFF_WORDS = ("转人工", "人工客服", "找人工", "真人客服", "人工服务")
HIGH_RISK_WORDS = ("投诉", "曝光", "举报", "起诉", "律师", "12315", "消协", "媒体")
EMOTION_WORDS = ("生气", "气死", "太差", "垃圾", "无语", "态度差", "不满", "失望", "差评", "什么破")


def prefilter(message: str) -> str | None:
    """返回 fast_path 名称：high_risk / user_request / greeting；未命中返回 None。"""
    text = message.strip().lower()
    if any(word in text for word in HIGH_RISK_WORDS) or any(word in text for word in EMOTION_WORDS):
        return "high_risk"
    if any(word in text for word in HANDOFF_WORDS):
        return "user_request"
    if any(word in text for word in GREETING_WORDS):
        return "greeting"
    return None
