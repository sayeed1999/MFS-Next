"""T-11 acceptance: the conversation endpoints over the real ChatEngine and graph.
FakeLLMClient and FakeMfsClient are injected through FastAPI dependency overrides."""

import logging
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from mcp_client.fake import FakeMfsClient

from ai.llm import LLMResponse, ToolCall, provider_timeout
from ai.llm.fake import FakeLLMClient
from ai.service import ChatEngine
from config import AISettings
from deps import get_chat, get_mfs
from main import app

CUSTOMER = "c-nadia"
PIN = "12345"
LOG = logging.getLogger("test.conversations")


def turn(name: str, args: dict[str, Any]) -> LLMResponse:
    return LLMResponse(
        text=None,
        tool_calls=[ToolCall(id="t0", name=name, arguments=args)],
        finish_reason="tool_calls",
        usage=None,
    )


HELP = turn("show_help", {"reason": "greeting"})


class Harness:
    def __init__(self, client: TestClient) -> None:
        self.client = client
        self.mfs = FakeMfsClient()
        self.model = FakeLLMClient([])
        settings = AISettings(llm_provider="anthropic", anthropic_api_key="x")
        self.engine = ChatEngine(settings, self.mfs, self.model, LOG)

    def script(self, *items: LLMResponse | BaseException) -> None:
        self.model._script.extend(items)

    def start(self) -> str:
        res = self.client.post("/v1/conversations", json={"customer_id": CUSTOMER})
        assert res.status_code == 201
        return res.json()["conversation_id"]

    def say(self, cid: str, text: str) -> Any:
        return self.client.post(f"/v1/conversations/{cid}/messages", json={"text": text})

    def pin(self, cid: str, pin: str) -> Any:
        return self.client.post(f"/v1/conversations/{cid}/pin", json={"pin": pin})


@pytest.fixture
def h() -> Iterator[Harness]:
    with TestClient(app, raise_server_exceptions=False) as client:
        harness = Harness(client)
        app.dependency_overrides[get_chat] = lambda: harness.engine
        app.dependency_overrides[get_mfs] = lambda: harness.mfs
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


# POST /v1/conversations


def test_start_conversation_returns_idle_reply(h: Harness) -> None:
    res = h.client.post("/v1/conversations", json={"customer_id": CUSTOMER})
    assert res.status_code == 201
    body = res.json()
    assert set(body) == {
        "conversation_id",
        "state",
        "input_mode",
        "balance_poisha",
        "messages",
        "suggestions",
        "progress",
    }
    assert body["state"] == "idle" and body["input_mode"] == "text"
    assert body["messages"] == []
    assert body["balance_poisha"] == 50000
    assert body["conversation_id"]


def test_start_conversation_unknown_customer_404(h: Harness) -> None:
    res = h.client.post("/v1/conversations", json={"customer_id": "c-nobody"})
    assert_error(res, 404, "CUSTOMER_NOT_FOUND")


@pytest.mark.parametrize(
    "body", [{}, {"customer_id": ""}, {"customer_id": 7}, {"customer_id": CUSTOMER, "x": 1}]
)
def test_start_conversation_validation(h: Harness, body: dict[str, Any]) -> None:
    assert_error(h.client.post("/v1/conversations", json=body), 400, "VALIDATION_ERROR")


def test_start_conversation_mfs_down_503(h: Harness) -> None:
    h.mfs.unavailable = True
    res = h.client.post("/v1/conversations", json={"customer_id": CUSTOMER})
    assert_error(res, 503, "MFS_UNAVAILABLE")


# POST .../messages


def test_message_hi_returns_help_card(h: Harness) -> None:
    h.script(HELP)
    cid = h.start()
    res = h.say(cid, "hi")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["conversation_id"] == cid
    cards = [m["card"] for m in body["messages"] if m["card"]]
    assert any(c["type"] == "help" for c in cards)


@pytest.mark.parametrize("text", ["   ", "", "x" * 501])
def test_message_text_validation(h: Harness, text: str) -> None:
    cid = h.start()
    assert_error(h.say(cid, text), 400, "VALIDATION_ERROR")
    assert h.model.requests == []


def test_message_text_500_chars_after_trim_is_accepted(h: Harness) -> None:
    h.script(HELP)
    cid = h.start()
    assert h.say(cid, "  " + "x" * 500 + "  ").status_code == 200
    assert h.model.requests[0]["messages"][-1].text == "x" * 500


def test_message_body_with_pin_is_rejected(h: Harness) -> None:
    cid = h.start()
    res = h.client.post(f"/v1/conversations/{cid}/messages", json={"text": "hi", "pin": PIN})
    assert_error(res, 400, "VALIDATION_ERROR")
    assert PIN not in res.text
    assert h.model.requests == []


def test_message_unknown_conversation_404(h: Harness) -> None:
    assert_error(h.say("missing", "hi"), 404, "CONVERSATION_NOT_FOUND")


def test_provider_timeout_is_503(h: Harness) -> None:
    h.script(provider_timeout())
    cid = h.start()
    assert_error(h.say(cid, "hi"), 503, "AI_PROVIDER_TIMEOUT")


def test_second_message_sees_first_and_new_conversation_is_fresh(h: Harness) -> None:
    h.script(HELP, HELP, HELP)
    cid = h.start()
    assert h.say(cid, "hi").status_code == 200
    assert h.say(cid, "what can you do").status_code == 200
    second = [m.text for m in h.model.requests[1]["messages"]]
    assert second[0] == "hi" and second[-1] == "what can you do"

    fresh = h.start()
    assert fresh != cid
    assert h.say(fresh, "hello again").status_code == 200
    third = [m.text for m in h.model.requests[2]["messages"]]
    assert third == ["hello again"]


# POST .../pin


@pytest.mark.parametrize("pin", ["12a45", "1234", "123456", "", 12345])
def test_pin_validation(h: Harness, pin: Any) -> None:
    cid = h.start()
    assert_error(h.pin(cid, pin), 400, "VALIDATION_ERROR")


def test_pin_in_idle_state_409(h: Harness) -> None:
    cid = h.start()
    assert_error(h.pin(cid, PIN), 409, "NO_PENDING_PIN")


def test_pin_unknown_conversation_404(h: Harness) -> None:
    assert_error(h.pin("missing", PIN), 404, "CONVERSATION_NOT_FOUND")


async def _await_pin(engine: ChatEngine, cid: str) -> None:
    """Put the thread at the PIN interrupt (graph fixture, as in test_graph.py)."""
    config = {"configurable": {"thread_id": cid}}
    values = {
        "phase": "awaiting_pin",
        "tries_left": 3,
        "action": "send_money",
        "action_id": "0193a1b2-0000-7000-8000-000000000001",
        "slots": {"receiver": "Rafiq Ahmed", "amount_taka": 50},
        "auto_approve": False,
    }
    await engine._graph.aupdate_state(config, values, as_node="prepare_pin")
    await engine._graph.ainvoke(None, config)


def test_pin_request_logs_never_contain_the_pin(
    h: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    cid = h.start()
    while PIN in cid:  # a random id could contain the digits by chance
        cid = h.start()
    h.client.portal.call(_await_pin, h.engine, cid)  # type: ignore[union-attr]
    with caplog.at_level(logging.DEBUG):
        res = h.client.post(
            f"/v1/conversations/{cid}/pin", json={"pin": PIN}, headers={"X-Request-ID": "rid-pin"}
        )
        assert_error(h.pin(cid, "12a45"), 400, "VALIDATION_ERROR")
    assert res.status_code == 200, res.text
    assert any(getattr(r, "fields", {}).get("path", "").endswith("/pin") for r in caplog.records)
    for record in caplog.records:
        dumped = record.getMessage() + repr(getattr(record, "fields", None)) + repr(record.args)
        assert PIN not in dumped
        assert "12a45" not in dumped
    assert PIN not in caplog.text


def test_message_logs_never_contain_the_text(h: Harness, caplog: pytest.LogCaptureFixture) -> None:
    h.script(HELP)
    cid = h.start()
    secret = "walrus-9921-quartz"
    with caplog.at_level(logging.DEBUG):
        assert h.say(cid, secret).status_code == 200
    assert secret not in caplog.text
