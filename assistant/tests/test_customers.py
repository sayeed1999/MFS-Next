"""T-08 acceptance: customers, auto-approve settings and demo reset over FakeMfsClient,
injected through FastAPI dependency overrides."""

import logging
import os
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from mcp_client.fake import FakeMfsClient

from ai.llm.fake import FakeLLMClient
from ai.service import ChatEngine
from config import AISettings
from deps import get_chat, get_mfs
from main import app

CUSTOMER = "c-nadia"
SETTINGS = "/v1/customers/c-nadia/settings"
ALL_OFF = {"auto_approve": {"send_money": False, "cash_out": False, "mobile_recharge": False}}


class SpyEngine:
    def __init__(self) -> None:
        self.resets = 0

    def reset_all(self) -> None:
        self.resets += 1


class Harness:
    def __init__(self, client: TestClient) -> None:
        self.client = client
        self.mfs = FakeMfsClient()
        self.engine = SpyEngine()

    def put(self, action: str, body: Any, customer_id: str = CUSTOMER) -> Any:
        url = f"/v1/customers/{customer_id}/settings/auto-approve/{action}"
        return self.client.put(url, json=body)


@pytest.fixture
def h() -> Iterator[Harness]:
    with TestClient(app, raise_server_exceptions=False) as client:
        harness = Harness(client)
        app.dependency_overrides[get_mfs] = lambda: harness.mfs
        app.dependency_overrides[get_chat] = lambda: harness.engine
        try:
            yield harness
        finally:
            app.dependency_overrides.clear()


def assert_error(res: Any, status: int, code: str) -> None:
    assert res.status_code == status, res.text
    body = res.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str)
    assert isinstance(body["error"]["details"], list)


# GET /v1/customers


def test_list_customers(h: Harness) -> None:
    res = h.client.get("/v1/customers")
    assert res.status_code == 200
    body = res.json()
    assert set(body) == {"customers", "agents"}
    customers, agents = body["customers"], body["agents"]
    assert customers and agents
    for c in customers:
        assert set(c) == {"customer_id", "name", "number", "balance_poisha", "demo_pin"}
        assert c["demo_pin"] == "12345" and len(c["number"]) == 11
    for a in agents:
        assert set(a) == {"agent_id", "name", "number"}
    assert [c["name"] for c in customers] == sorted(c["name"] for c in customers)
    assert [a["name"] for a in agents] == sorted(a["name"] for a in agents)
    assert h.mfs.calls == ["list_accounts"]


def test_list_customers_mfs_down_503(h: Harness) -> None:
    h.mfs.unavailable = True
    assert_error(h.client.get("/v1/customers"), 503, "MFS_UNAVAILABLE")


# GET /v1/customers/{id}


def test_get_customer(h: Harness) -> None:
    res = h.client.get(f"/v1/customers/{CUSTOMER}")
    assert res.status_code == 200
    assert res.json() == {
        "customer_id": CUSTOMER,
        "name": "Nadia Akter",
        "number": "01711234567",
        "balance_poisha": 50000,
    }


def test_get_customer_unknown_404(h: Harness) -> None:
    assert_error(h.client.get("/v1/customers/c-nobody"), 404, "CUSTOMER_NOT_FOUND")


def test_get_customer_agent_id_is_not_a_customer(h: Harness) -> None:
    assert_error(h.client.get("/v1/customers/a-mirpur"), 404, "CUSTOMER_NOT_FOUND")


# Settings


def test_fresh_settings_all_false(h: Harness) -> None:
    res = h.client.get(SETTINGS)
    assert res.status_code == 200
    assert res.json() == ALL_OFF


def test_settings_unknown_customer_404(h: Harness) -> None:
    assert_error(h.client.get("/v1/customers/c-nobody/settings"), 404, "CUSTOMER_NOT_FOUND")


@pytest.mark.parametrize("body", [{"enabled": True}, {"enabled": True, "consent": False}])
def test_enable_without_consent_400_and_no_mcp_call(h: Harness, body: dict[str, Any]) -> None:
    assert_error(h.put("send_money", body), 400, "CONSENT_REQUIRED")
    assert h.mfs.calls == []


def test_enable_with_consent_then_disable(h: Harness) -> None:
    res = h.put("send_money", {"enabled": True, "consent": True})
    assert res.status_code == 200
    assert res.json() == {
        "auto_approve": {"send_money": True, "cash_out": False, "mobile_recharge": False}
    }
    assert h.client.get(SETTINGS).json()["auto_approve"]["send_money"] is True

    res = h.put("send_money", {"enabled": False})
    assert res.status_code == 200
    assert res.json() == ALL_OFF


def test_settings_are_per_customer(h: Harness) -> None:
    assert h.put("cash_out", {"enabled": True, "consent": True}).status_code == 200
    assert h.client.get("/v1/customers/c-tania/settings").json() == ALL_OFF


@pytest.mark.parametrize(
    ("action", "body"),
    [
        ("pay_bill", {"enabled": True, "consent": True}),
        ("send_money", {}),
        ("send_money", {"consent": True}),
        ("send_money", {"enabled": "yes"}),
        ("send_money", {"enabled": False, "extra": 1}),
    ],
)
def test_auto_approve_validation(h: Harness, action: str, body: dict[str, Any]) -> None:
    assert_error(h.put(action, body), 400, "VALIDATION_ERROR")
    assert h.mfs.calls == []


def test_auto_approve_unknown_customer_404(h: Harness) -> None:
    res = h.put("send_money", {"enabled": False}, customer_id="c-nobody")
    assert_error(res, 404, "CUSTOMER_NOT_FOUND")


# POST /v1/demo/reset


def test_demo_reset_calls_mfs_then_engine_once(h: Harness) -> None:
    assert h.put("send_money", {"enabled": True, "consent": True}).status_code == 200
    h.mfs.calls.clear()
    res = h.client.post("/v1/demo/reset")
    assert res.status_code == 200
    assert res.json() == {"status": "reset"}
    assert h.mfs.calls.count("reset_demo") == 1
    assert h.engine.resets == 1
    assert h.client.get(SETTINGS).json() == ALL_OFF


def test_demo_reset_mfs_down_503_keeps_conversations(h: Harness) -> None:
    h.mfs.unavailable = True
    assert_error(h.client.post("/v1/demo/reset"), 503, "MFS_UNAVAILABLE")
    assert h.engine.resets == 0


def test_demo_reset_drops_real_conversations() -> None:
    """A real ChatEngine: a conversation is gone after a reset."""
    mfs = FakeMfsClient()
    settings = AISettings(llm_provider="anthropic", anthropic_api_key="x")
    engine = ChatEngine(settings, mfs, FakeLLMClient([]), logging.getLogger("test.customers"))
    with TestClient(app, raise_server_exceptions=False) as client:
        app.dependency_overrides[get_mfs] = lambda: mfs
        app.dependency_overrides[get_chat] = lambda: engine
        try:
            start = client.post("/v1/conversations", json={"customer_id": CUSTOMER})
            cid = start.json()["conversation_id"]
            assert client.post("/v1/demo/reset").status_code == 200
            res = client.post(f"/v1/conversations/{cid}/messages", json={"text": "hi"})
            assert_error(res, 404, "CONVERSATION_NOT_FOUND")
        finally:
            app.dependency_overrides.clear()


@pytest.mark.skipif(not os.environ.get("LIVE_MFS_MCP_URL"), reason="needs a running mfs")
def test_live_mfs_lists_20_customers_and_3_agents() -> None:
    """Run with LIVE_MFS_MCP_URL=http://localhost:8080/mcp against a freshly seeded mfs."""
    from mcp_client import MfsClientConfig
    from mcp_client.http import HttpMfsClient

    from logger import get_logger

    live = HttpMfsClient(
        MfsClientConfig(url=os.environ["LIVE_MFS_MCP_URL"], timeout_seconds=5),
        get_logger("test.live"),
        lambda: None,
    )
    with TestClient(app) as client:
        app.dependency_overrides[get_mfs] = lambda: live
        try:
            body = client.get("/v1/customers").json()
        finally:
            app.dependency_overrides.clear()
    assert len(body["customers"]) == 20 and len(body["agents"]) == 3
    assert {c["demo_pin"] for c in body["customers"]} == {"12345"}
    assert [c["name"] for c in body["customers"]] == sorted(c["name"] for c in body["customers"])
