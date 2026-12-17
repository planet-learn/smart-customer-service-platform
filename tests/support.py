import json

from fastapi.testclient import TestClient

from app.deps import Deps
from app.llm.stub import StubLLM
from app.main import create_app


class CountingStubLLM(StubLLM):
    def __init__(self) -> None:
        self.calls = 0

    async def complete(self, prompt: str, system: str | None = None) -> str:
        self.calls += 1
        return await super().complete(prompt, system)


class ScriptedLLM(StubLLM):
    """按顺序返回预设输出，用来验证路由修复重试与解析失败降级。"""

    def __init__(self, outputs: list[str]) -> None:
        self.outputs = list(outputs)
        self.calls = 0

    async def complete(self, prompt: str, system: str | None = None) -> str:
        self.calls += 1
        return self.outputs.pop(0) if self.outputs else "无法解析"


def make_client(llm: StubLLM | None = None, **deps) -> TestClient:
    return TestClient(create_app(deps=Deps(llm=llm or StubLLM(), **deps)))


def chat(client: TestClient, message: str, session_id: str = "s-1") -> list[tuple[str, dict]]:
    response = client.post("/api/chat", json={"session_id": session_id, "message": message})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    return parse_sse(response.text)


def parse_sse(raw: str) -> list[tuple[str, dict]]:
    events = []
    for block in raw.strip().split("\n\n"):
        lines = [line for line in block.splitlines() if line]
        name = next(line[len("event: "):] for line in lines if line.startswith("event: "))
        payload = next(line[len("data: "):] for line in lines if line.startswith("data: "))
        events.append((name, json.loads(payload)))
    return events


def event_names(events: list[tuple[str, dict]]) -> list[str]:
    return [name for name, _ in events]


def reply_text(events: list[tuple[str, dict]]) -> str:
    return "".join(payload["text"] for name, payload in events if name == "token")


def done_payload(events: list[tuple[str, dict]]) -> dict:
    names = event_names(events)
    assert names[-1] == "done"
    return events[-1][1]


def event_payload(events: list[tuple[str, dict]], name: str) -> dict:
    matched = [payload for event, payload in events if event == name]
    assert matched, f"未收到 {name} 事件，实际事件：{event_names(events)}"
    return matched[0]
