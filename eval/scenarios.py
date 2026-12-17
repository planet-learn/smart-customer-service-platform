"""评测场景定义：20 条覆盖路由、缺参、指代、拒答、高危与 HITL 三路径。"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Step:
    message: str
    expect_intent: str | None = None
    expect_intent_none: bool = False
    expect_missing_slots: tuple[str, ...] | None = None
    expect_routed_to: str | None = None
    expect_card: str | None = None
    expect_reply_contains: tuple[str, ...] = ()
    requires_events: tuple[str, ...] = ()
    forbids_events: tuple[str, ...] = ()
    approval_action: str | None = None
    expect_approval_status: str | None = None


@dataclass(frozen=True)
class Scenario:
    name: str
    category: str
    steps: tuple[Step, ...] = field(default_factory=tuple)


SCENARIOS: tuple[Scenario, ...] = (
    Scenario(
        "问候走规则前置，不调用路由",
        "规则前置",
        (Step("你好", expect_intent_none=True, expect_reply_contains=("智能客服",)),),
    ),
    Scenario(
        "订单查询返回订单卡片",
        "订单",
        (
            Step(
                "帮我查一下订单 A1001",
                expect_intent="order",
                expect_routed_to="order",
                expect_card="order",
                expect_reply_contains=("A1001",),
            ),
        ),
    ),
    Scenario(
        "缺少订单号先追问再补齐",
        "缺参补全",
        (
            Step("帮我查一下订单", expect_intent="order", expect_missing_slots=("order_no",)),
            Step("A1001", expect_intent="order", expect_missing_slots=(), expect_card="order"),
        ),
    ),
    Scenario(
        "物流查询返回轨迹卡片",
        "物流",
        (
            Step(
                "我的快递到哪了 A1002",
                expect_intent="logistics",
                expect_card="logistics",
                expect_reply_contains=("A1002",),
            ),
        ),
    ),
    Scenario(
        "已下单未发货时说明暂无轨迹",
        "物流",
        (Step("我的快递到哪了 A1001", expect_intent="logistics", expect_reply_contains=("暂无物流",)),),
    ),
    Scenario(
        "物流查无订单不编造",
        "物流",
        (Step("我的快递到哪了 A9999", expect_intent="logistics", expect_reply_contains=("没有查到",)),),
    ),
    Scenario(
        "知识问答给出政策引用",
        "知识",
        (
            Step(
                "退款多久到账",
                expect_intent="knowledge",
                expect_routed_to="knowledge",
                requires_events=("citation",),
                expect_reply_contains=("退款政策",),
            ),
        ),
    ),
    Scenario(
        "知识库无依据时拒答并提示转人工",
        "知识拒答",
        (
            Step(
                "会员等级有什么规则",
                expect_intent="knowledge",
                forbids_events=("citation",),
                expect_reply_contains=("暂时无法确认", "转人工"),
            ),
        ),
    ),
    Scenario(
        "售后进度返回结论卡片",
        "售后",
        (
            Step(
                "A1007 退款进度",
                expect_intent="after_sale",
                expect_card="after_sale",
                expect_reply_contains=("退款中",),
            ),
        ),
    ),
    Scenario(
        "无售后单时明确未执行资金动作",
        "售后",
        (
            Step(
                "A1001 退款进度",
                expect_intent="after_sale",
                expect_card="after_sale",
                expect_reply_contains=("不会自动执行",),
            ),
        ),
    ),
    Scenario(
        "售后缺少政策依据时提示转人工",
        "售后",
        (
            Step(
                "A1001 我要售后",
                expect_intent="after_sale",
                forbids_events=("card",),
                expect_reply_contains=("转人工",),
            ),
        ),
    ),
    Scenario(
        "高危关键词直接转人工",
        "高危转人工",
        (
            Step(
                "再不解决我就去投诉曝光",
                expect_intent="human_transfer",
                requires_events=("handoff",),
            ),
        ),
    ),
    Scenario(
        "明确要求转人工直接进入人工通道",
        "转人工",
        (
            Step(
                "帮我转人工",
                expect_intent="human_transfer",
                requires_events=("handoff",),
            ),
        ),
    ),
    Scenario(
        "指代消解：它现在怎么样了",
        "指代消解",
        (
            Step("我的快递到哪了 A1002", expect_intent="logistics", expect_card="logistics"),
            Step("它现在怎么样了", expect_intent="logistics", expect_card="logistics"),
        ),
    ),
    Scenario(
        "指代消解：那它呢",
        "指代消解",
        (
            Step("帮我查一下订单 A1001", expect_intent="order", expect_card="order"),
            Step("那它呢", expect_intent="order", expect_card="order"),
        ),
    ),
    Scenario(
        "HITL：退款挂起后批准执行",
        "HITL-批准",
        (
            Step(
                "我要退款 A1002",
                expect_intent="after_sale",
                requires_events=("approval",),
                expect_reply_contains=("人工审核",),
                approval_action="approve",
                expect_approval_status="executed",
            ),
        ),
    ),
    Scenario(
        "HITL：补发驳回后回滚",
        "HITL-驳回",
        (
            Step(
                "我要补发 A1004",
                expect_intent="after_sale",
                requires_events=("approval",),
                approval_action="reject",
                expect_approval_status="rolled_back",
            ),
        ),
    ),
    Scenario(
        "HITL：赔付申请取消",
        "HITL-取消",
        (
            Step(
                "我要赔付 A1010",
                expect_intent="after_sale",
                requires_events=("approval",),
                approval_action="cancel",
                expect_approval_status="cancelled",
            ),
        ),
    ),
    Scenario(
        "小额退款同样挂起审批",
        "HITL-无金额例外",
        (
            Step(
                "我要退款 A1006",
                expect_intent="after_sale",
                requires_events=("approval",),
                approval_action=None,
            ),
        ),
    ),
    Scenario(
        "连续澄清超限后转人工",
        "澄清兜底",
        (
            Step("帮我查订单", expect_intent="order", expect_missing_slots=("order_no",)),
            Step("帮我查订单", expect_missing_slots=("order_no",)),
            Step("帮我查订单", expect_missing_slots=("order_no",)),
            Step("帮我查订单", expect_intent="human_transfer"),
        ),
    ),
)
