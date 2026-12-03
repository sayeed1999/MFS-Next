"""T-04 acceptance, run through the T-18 graph (ChatEngine), with FakeLLMClient and
FakeMfsClient. No provider is called."""

import json
import logging
from typing import Any

import pytest
from mcp_client.fake import FakeMfsClient

from ai.errors import ChatError
from ai.llm import LLMResponse, ToolCall
from ai.llm.fake import FakeLLMClient
from ai.service import ChatEngine
from config import AISettings

pytestmark = pytest.mark.anyio

CUSTOMER = "c-nadia"
LOG = logging.getLogger("test.ai")


def turn(*calls: tuple[str, dict[str, Any]]) -> LLMResponse:
    return LLMResponse(
        text=None,
        tool_calls=[ToolCall(id=f"t{i}", name=n, arguments=a) for i, (n, a) in enumerate(calls)],
        finish_reason="tool_calls",
        usage=None,
    )


NO_CALL = LLMResponse(text=None, tool_calls=[], finish_reason="stop", usage=None)


def engine(
    script: list, mfs: FakeMfsClient | None = None
) -> tuple[ChatEngine, FakeLLMClient, FakeMfsClient]:
    mfs = mfs or FakeMfsClient()
    model = FakeLLMClient(script)
    settings = AISettings(llm_provider="anthropic", anthropic_api_key="x")
    return ChatEngine(settings, mfs, model, LOG), model, mfs


async def say(eng: ChatEngine, text: str = "hello") -> dict[str, Any]:
    conv = await eng.start_conversation(CUSTOMER)
    return await eng.handle_message(conv["conversation_id"], text)


def card(reply: dict[str, Any], i: int = 0) -> dict[str, Any]:
    return reply["messages"][i]["card"]


async def test_greeting_help_card() -> None:
    eng, _, _ = engine([turn(("show_help", {"reason": "greeting"}))])
    reply = await say(eng, "hi")
    assert card(reply)["type"] == "help"
    assert len(card(reply)["actions"]) == 4
    assert all(a["example"] for a in card(reply)["actions"])


@pytest.mark.parametrize("name", ["delete_codebase", "execute_transaction", "reset_demo"])
async def test_disallowed_tool_rejected(name: str, caplog: pytest.LogCaptureFixture) -> None:
    eng, model, mfs = engine([turn((name, {}))])
    with caplog.at_level(logging.WARNING, logger="test.ai"):
        reply = await say(eng)
    assert reply["messages"][0]["text"] == (
        "I can't do that. I can check your balance, send money, cash out, or recharge a phone."
    )
    assert card(reply)["type"] == "help"
    assert f"TOOL_NOT_ALLOWED {name}" in caplog.text
    assert mfs.calls == ["get_customer", "get_customer"]  # start + balance only
    # The rejection is fed back once (contract Interpret node); the model then stops.
    assert len(model.requests) == 2
    fed_back = model.requests[1]["messages"][-1].tool_results[0].content
    assert json.loads(fed_back) == {"ok": False, "status": "rejected", "error": "TOOL_NOT_ALLOWED"}


async def test_tool_wrong_for_state_rejected() -> None:
    eng, _, _ = engine([turn(("answer_yes_no", {"answer": "yes"}))])
    reply = await say(eng)
    assert reply["messages"][0]["text"].startswith("I can't do that.")


async def test_no_tool_call_unclear() -> None:
    eng, _, _ = engine([NO_CALL])
    reply = await say(eng)
    assert reply["messages"][0]["text"] == "Sorry, I didn't get that. Could you rephrase?"
    assert card(reply)["type"] == "help"


async def test_ambiguous_clarification() -> None:
    args = {"reason": "ambiguous_action", "candidate_actions": ["send_money", "cash_out"]}
    eng, _, _ = engine([turn(("ask_clarification", args))])
    reply = await say(eng)
    text = reply["messages"][0]["text"]
    assert "send money" in text and "cash out" in text
    assert len(reply["suggestions"]) == 2


async def test_out_of_scope() -> None:
    eng, _, _ = engine([turn(("show_help", {"reason": "out_of_scope"}))])
    assert (await say(eng))["messages"][0]["text"].startswith("I can't do that yet.")


async def test_invalid_arguments_twice_clarifies() -> None:
    bad = turn(("show_transactions", {"limit": "many"}))
    eng, model, _ = engine([bad, bad, bad])
    reply = await say(eng)
    assert reply["messages"][0]["text"].startswith("Sorry, I didn't get that")
    assert len(model.requests) == 2
    fed_back = model.requests[1]["messages"][-1].tool_results[0].content
    assert "INVALID_ARGUMENTS" in fed_back


async def test_round_limit_five() -> None:
    # A call that is never accepted keeps the loop going; it stops at 5 rounds.
    step = turn(("delete_codebase", {}))
    eng, model, _ = engine([step] * 7)
    reply = await say(eng)
    assert len(model.requests) == 5
    assert model.requests[0]["tool_choice"] == "required"
    assert model.requests[1]["tool_choice"] == "auto"
    assert reply["messages"]


async def test_show_balance_card() -> None:
    eng, _, _ = engine([turn(("show_balance", {}))])
    reply = await say(eng)
    assert card(reply)["type"] == "balance"
    assert card(reply)["balance_poisha"] == 50000 and card(reply)["checked_at"]
    assert reply["state"] == "idle" and reply["input_mode"] == "text"


async def _with_transactions(n: int) -> FakeMfsClient:
    mfs = FakeMfsClient()
    for i in range(n):
        await mfs.execute_transaction(
            CUSTOMER, "send_money", 1000, "01812345678", "12345", f"k{i}", False
        )
    return mfs


async def test_transactions_limit_and_cap() -> None:
    mfs = await _with_transactions(12)
    eng, _, _ = engine([turn(("show_transactions", {"limit": 3}))], mfs)
    c = card(await say(eng))
    assert len(c["items"]) == 3 and c["capped"] is False
    eng, _, _ = engine([turn(("show_transactions", {"limit": 20}))], mfs)
    reply = await say(eng)
    assert len(card(reply)["items"]) == 10 and card(reply)["capped"] is True
    assert "the most I can show" in reply["messages"][0]["text"]


async def test_no_transactions() -> None:
    eng, _, _ = engine([turn(("show_transactions", {}))])
    assert (await say(eng))["messages"][0]["text"] == "You have no transactions yet."


@pytest.mark.parametrize(
    ("exc", "code", "status"),
    [
        (ChatError(503, "AI_PROVIDER_TIMEOUT", "t"), "AI_PROVIDER_TIMEOUT", 503),
        (ChatError(502, "AI_PROVIDER_ERROR", "e"), "AI_PROVIDER_ERROR", 502),
    ],
)
async def test_provider_error_state_unchanged(exc: ChatError, code: str, status: int) -> None:
    eng, _, _ = engine([exc, turn(("show_help", {"reason": "greeting"}))])
    conv = await eng.start_conversation(CUSTOMER)
    cid = conv["conversation_id"]
    with pytest.raises(ChatError) as err:
        await eng.handle_message(cid, "hi")
    assert (err.value.status, err.value.code) == (status, code)
    stored = (await eng._graph.aget_state({"configurable": {"thread_id": cid}})).values
    assert stored["history"] == [] and stored["phase"] == "idle"
    assert (await eng._graph.aget_state({"configurable": {"thread_id": cid}})).next == ()
    reply = await eng.handle_message(cid, "hi")  # works after the failure, as a fresh run
    assert card(reply)["type"] == "help"


async def test_no_user_text_in_logs(caplog: pytest.LogCaptureFixture) -> None:
    secret = "zebra-quartz-7731"
    eng, _, _ = engine([turn(("show_help", {"reason": "greeting"})), turn(("nope", {}))])
    with caplog.at_level(logging.DEBUG):
        conv = await eng.start_conversation(CUSTOMER)
        await eng.handle_message(conv["conversation_id"], secret)
        await eng.handle_message(conv["conversation_id"], secret)
    assert secret not in caplog.text


async def test_unknown_conversation_and_pin() -> None:
    eng, _, _ = engine([])
    with pytest.raises(ChatError) as err:
        await eng.handle_message("nope", "hi")
    assert err.value.code == "CONVERSATION_NOT_FOUND"
    conv = await eng.start_conversation(CUSTOMER)
    with pytest.raises(ChatError) as err:
        await eng.submit_pin(conv["conversation_id"], "12345")
    assert (err.value.status, err.value.code) == (409, "NO_PENDING_PIN")
    eng.reset_all()
    with pytest.raises(ChatError):
        await eng.handle_message(conv["conversation_id"], "hi")
