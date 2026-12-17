"""评测脚本：20 条场景全部走 HTTP seam，输出通过率、失败原因、节点轨迹与耗时。"""

import json
import sys
import time
from dataclasses import dataclass, field

from fastapi.testclient import TestClient

from app.main import create_app
from eval.scenarios import SCENARIOS, Scenario, Step


@dataclass
class ScenarioResult:
    name: str
    category: str
    passed: bool
    duration_ms: float
    failures: list[str] = field(default_factory=list)
    traces: list[str] = field(default_factory=list)


def parse_sse(raw: str) -> list[tuple[str, dict]]:
    events = []
    for block in raw.strip().split("\n\n"):
        lines = [line for line in block.splitlines() if line]
        name = next((line[7:] for line in lines if line.startswith("event: ")), "")
        data = next((line[6:] for line in lines if line.startswith("data: ")), "{}")
        if name:
            events.append((name, json.loads(data)))
    return events


def post_chat(client: TestClient, session_id: str, message: str) -> list[tuple[str, dict]]:
    response = client.post("/api/chat", json={"session_id": session_id, "message": message})
    if response.status_code != 200:
        raise AssertionError(f"HTTP {response.status_code}: {response.text[:120]}")
    return parse_sse(response.text)


def trajectory(events: list[tuple[str, dict]]) -> str:
    names: list[str] = []
    for name, _ in events:
        if names and names[-1].startswith(name) and name == "token":
            count = int(names[-1].split("×")[1]) if "×" in names[-1] else 1
            names[-1] = f"token×{count + 1}"
        else:
            names.append(name)
    return " → ".join(names)


def done_payload(events: list[tuple[str, dict]]) -> dict:
    for name, payload in reversed(events):
        if name == "done":
            return payload
    raise AssertionError("缺少 done 事件")


def check_step(
    client: TestClient, session_id: str, step: Step, state: dict
) -> tuple[list[str], list[tuple[str, dict]]]:
    events = post_chat(client, session_id, step.message)
    payload = done_payload(events)
    names = [name for name, _ in events]
    failures: list[str] = []

    if step.expect_intent is not None and payload["intent"] != step.expect_intent:
        failures.append(f"意图应为 {step.expect_intent}，实际 {payload['intent']}")
    if step.expect_intent_none and payload["intent"] is not None:
        failures.append(f"意图应为空，实际 {payload['intent']}")
    if step.expect_missing_slots is not None and payload["missing_slots"] != list(step.expect_missing_slots):
        failures.append(f"缺参应为 {list(step.expect_missing_slots)}，实际 {payload['missing_slots']}")
    if step.expect_routed_to is not None and payload["routed_to"] != step.expect_routed_to:
        failures.append(f"路由目标应为 {step.expect_routed_to}，实际 {payload['routed_to']}")
    if step.expect_card:
        card_types = [item["type"] for name, item in events if name == "card"]
        if step.expect_card not in card_types:
            failures.append(f"缺少 {step.expect_card} 卡片，实际 {card_types}")
    reply = "".join(item["text"] for name, item in events if name == "token")
    for text in step.expect_reply_contains:
        if text not in reply:
            failures.append(f"回复缺少「{text}」")
    for name in step.requires_events:
        if name not in names:
            failures.append(f"缺少 {name} 事件")
    for name in step.forbids_events:
        if name in names:
            failures.append(f"不应出现 {name} 事件")

    approval = next((item for name, item in events if name == "approval"), None)
    if approval:
        state["approval"] = approval
    if step.approval_action:
        if not approval:
            failures.append("没有产生审批单，无法执行审批动作")
            return failures, events
        response = client.post(
            f"/api/approvals/{approval['id']}/{step.approval_action}",
            json={"operator": "eval-runner"},
        )
        if response.status_code != 200:
            failures.append(f"审批接口返回 {response.status_code}")
        elif step.expect_approval_status and response.json()["status"] != step.expect_approval_status:
            failures.append(
                f"审批状态应为 {step.expect_approval_status}，实际 {response.json()['status']}"
            )
    return failures, events


def tool_calls(snapshot: dict) -> dict[str, int]:
    return {name: int(bucket["calls"]) for name, bucket in snapshot["tools"].items()}


def tools_delta(before: dict[str, int], snapshot: dict) -> str:
    calls = tool_calls(snapshot)
    changes = [
        f"{name}×{count - before.get(name, 0)}"
        for name, count in calls.items()
        if count > before.get(name, 0)
    ]
    return "、".join(changes) or "无工具调用"


def run_scenario(client: TestClient, index: int, scenario: Scenario, metrics) -> ScenarioResult:
    session_id = f"eval-{index:02d}"
    started = time.perf_counter()
    result = ScenarioResult(scenario.name, scenario.category, True, 0.0)
    state: dict = {}
    before = tool_calls(metrics.snapshot())
    for step in scenario.steps:
        try:
            failures, events = check_step(client, session_id, step, state)
        except AssertionError as exc:
            failures, events = [str(exc)], []
        if failures:
            result.passed = False
            result.failures.extend(f"{step.message}：{reason}" for reason in failures)
        tools = tools_delta(before, metrics.snapshot())
        result.traces.append(f"{step.message} → {trajectory(events)} | 工具：{tools}")
        before = tool_calls(metrics.snapshot())
    result.duration_ms = (time.perf_counter() - started) * 1000
    return result


def main() -> int:
    app = create_app()
    client = TestClient(app)
    metrics = app.state.deps.metrics
    results = [
        run_scenario(client, index, scenario, metrics)
        for index, scenario in enumerate(SCENARIOS, start=1)
    ]

    print(f"评测场景：{len(results)} 条\n")
    header = f"{'#':<3}{'结果':<6}{'耗时':<10}{'分类':<14}场景"
    print(header)
    print("-" * 96)
    for index, result in enumerate(results, start=1):
        mark = "PASS" if result.passed else "FAIL"
        print(f"{index:<3}{mark:<6}{result.duration_ms:>7.0f}ms {result.category:<14}{result.name}")
        for trace in result.traces:
            print(f"     轨迹：{trace}")
    print("-" * 96)

    failed = [result for result in results if not result.passed]
    print(f"\n通过率：{len(results) - len(failed)}/{len(results)} = {(len(results) - len(failed)) / len(results):.0%}")
    print(f"总耗时：{sum(result.duration_ms for result in results):.0f}ms")

    if failed:
        print("\n失败原因：")
        for result in failed:
            for reason in result.failures:
                print(f"  - [{result.name}] {reason}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
