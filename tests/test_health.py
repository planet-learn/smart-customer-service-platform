import asyncio

from fastapi.testclient import TestClient

from app.config import Settings
from app.deps import Deps
from app.llm.stub import StubLLM
from app.main import create_app


def local_client(**settings) -> TestClient:
    return TestClient(create_app(Settings(**settings), Deps(llm=StubLLM())))


def test_health_reports_local_mode_and_dependency_availability():
    response = local_client().get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["mode"] == "local"
    assert body["dependencies"]["llm"] == {"name": "stub", "available": True}
    assert body["dependencies"]["memory"]["short_term"] == "in-memory"
    assert body["dependencies"]["memory"]["long_term"] == "sqlite"


def test_health_reflects_injected_mode():
    response = local_client(mode="production").get("/health")

    assert response.json()["mode"] == "production"


def test_create_app_without_injection_falls_back_to_local_defaults():
    body = TestClient(create_app()).get("/health").json()

    assert body["mode"] == "local"
    assert body["dependencies"]["llm"] == {"name": "stub", "available": True}


def test_settings_default_to_local_mode(monkeypatch):
    monkeypatch.delenv("SERVICE_MODE", raising=False)

    assert Settings.from_env().mode == "local"


def test_settings_read_mode_from_environment(monkeypatch):
    monkeypatch.setenv("SERVICE_MODE", "production")

    assert Settings.from_env().mode == "production"


def test_settings_ignore_blank_environment_value(monkeypatch):
    monkeypatch.setenv("SERVICE_MODE", "  ")

    assert Settings.from_env().mode == "local"


async def drain(chunks) -> list[str]:
    return [chunk async for chunk in chunks]


def test_stub_llm_streams_tokens_in_order():
    llm = StubLLM()

    chunks = asyncio.run(drain(llm.stream(prompt="退款多久到账")))

    assert chunks
    assert all(isinstance(chunk, str) and chunk for chunk in chunks)
    assert "".join(chunks) == "".join(chunks).strip()


def test_stub_llm_reports_healthy():
    assert asyncio.run(StubLLM().ping()) is True
