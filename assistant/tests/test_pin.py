"""T-10 acceptance: PIN interrupt, execute node, finish, auto-approve.
FakeLLMClient scripts the tool calls; FakeMfsClient; InMemorySaver. No provider is called."""

import logging
from typing import Any

import pytest
from mcp_client import MfsUnavailable
from mcp_client.fake import SEED_AGENTS, SEED_CUSTOMERS, FakeMfsClient

from ai import replies
from ai.errors import ChatError
from ai.graph import routing
from ai.graph.state import initial_state
from ai.llm import LLMResponse, ToolCall
from ai.llm.fake import FakeLLMClient
from ai.service import ChatEngine
from config import AISettings

pytestmark = pytest.mark.anyio

CUSTOMER = "c-nadia"  # 01711234567, balance 500 tk
PIN = "12345"
LOG = logging.getLogger("test.pin")
STEP_LABELS = ["Verifying PIN", "Processing payment", "Payment processed"]


def without_numbers(text: str) -> str:
    """The seed phone numbers contain the digits 12345 by chance: mask them before a PIN check."""
    for *_, number in [*SEED_CUSTOMERS, *SEED_AGENTS]:
        text = text.replace(number, "<number>")
    return text


def turn(*calls: tuple[str, dict[str, Any]]) -> LLMResponse:
    return LLMResponse(
        text=None,
        tool_calls=[ToolCall(id=f"t{i}", name=n, arguments=a) for i, (n, a) in enumerate(calls)],
        finish_reason="tool_calls",
        usage=None,
    )


def start(action: str, phrasing: str = "request", **slots: Any) -> LLMResponse:
    return turn(("start_action", {"action": action, "phrasing": phrasing, **slots}))


class Chat:
    def __init__(self, script: list[LLMResponse], mfs: FakeMfsClient | None = None) -> None:
        self.mfs = mfs or FakeMfsClient()
        self.model = FakeLLMClient(script)
        settings = AISettings(llm_provider="anthropic", anthropic_api_key="x")
        self.eng = ChatEngine(settings, self.mfs, self.model, LOG)
        self.cid = ""

    async def open(self) -> "Chat":
        self.cid = (await self.eng.start_conversation(CUSTOMER))["conversation_id"]
        while PIN in self.cid:  # a random id could contain the digits by chance
            self.cid = (await self.eng.start_conversation(CUSTOMER))["conversation_id"]
        return self

    async def say(self, text: str = "...") -> dict[str, Any]:
        return await self.eng.handle_message(self.cid, text)

    async def pin(self, pin: str = PIN) -> dict[str, Any]:
        return await self.eng.submit_pin(self.cid, pin)

    async def snapshot(self) -> Any:
        return await self.eng._graph.aget_state({"configurable": {"thread_id": self.cid}})

    async def values(self) -> dict[str, Any]:
        return (await self.snapshot()).values

    async def balance(self) -> int:
        return (await self.mfs.get_customer(CUSTOMER)).balance_poisha

    async def tx_count(self) -> int:
        return len((await self.mfs.get_transactions(CUSTOMER, 10)).items)


async def chat(*script: LLMResponse, mfs: FakeMfsClient | None = None) -> Chat:
    return await Chat(list(script), mfs).open()


def texts(reply: dict[str, Any]) -> list[str]:
    return [m["text"] for m in reply["messages"]]


def cards(reply: dict[str, Any], kind: str | None = None) -> list[dict[str, Any]]:
    found = [m["card"] for m in reply["messages"] if m["card"]]
    return [c for c in found if kind is None or c["type"] == kind]


async def at_pin(*more: LLMResponse, mfs: FakeMfsClient | None = None) -> Chat:
    """Send 50 tk to Rafiq Ahmed, confirmed: the thread waits at the await_pin interrupt."""
    c = await chat(start("send_money", receiver="Rafiq Ahmed", amount=50), *more, mfs=mfs)
    await c.say("send 50 to rafiq ahmed")
    reply = await c.say("Confirm")
    assert cards(reply, "pin_request") == [{"type": "pin_request", "tries_left": 3}]
    assert (await c.snapshot()).next == ("await_pin",)
    return c


def record_keys(mfs: FakeMfsClient) -> list[str]:
    keys: list[str] = []
    real = mfs.execute_transaction

    async def spy(**kwargs: Any) -> Any:
        keys.append(kwargs["idempotency_key"])
        return await real(**kwargs)

    mfs.execute_transaction = spy  # type: ignore[method-assign]
    return keys


# Execution and receipt (R-05, R-06, R-07)


async def test_cash_out_receipt_fee_and_balance() -> None:
    c = await chat(start("cash_out", agent="01755000111", amount=100))
    summary = await c.say("cash out 100 at 01755000111")
    assert cards(summary, "summary")[0]["fee_poisha"] == 185
    await c.say("Confirm")
    reply = await c.pin()
    receipt = cards(reply, "receipt")[0]
    assert receipt["fee_poisha"] == 185 and receipt["balance_after_poisha"] == 39815
    assert receipt["amount_poisha"] == 10000 and receipt["action"] == "cash_out"
    assert receipt["counterparty"]["number"] == "01755000111"
    assert receipt["auto_approved"] is False
    assert reply["balance_poisha"] == 39815 and await c.balance() == 39815


async def test_correct_pin_processing_receipt_and_header_balance() -> None:
    c = await at_pin()
    action_id = (await c.values())["action_id"]
    keys = record_keys(c.mfs)
    reply = await c.pin()
    assert [card["type"] for card in cards(reply)] == ["processing", "receipt"]
    steps = cards(reply, "processing")[0]["steps"]
    assert [s["label"] for s in steps] == STEP_LABELS
    assert all(s["status"] == "done" for s in steps)
    receipt = cards(reply, "receipt")[0]
    assert receipt["transaction_code"].startswith("TX")
    assert receipt["amount_poisha"] == 5000 and receipt["fee_poisha"] == 0
    assert receipt["balance_after_poisha"] == 45000 and receipt["created_at"]
    assert receipt["counterparty"] == {"name": "Rafiq Ahmed", "number": "01812345678",
                                       "operator": None}  # fmt: skip
    assert reply["balance_poisha"] == 45000  # header balance updated
    assert reply["state"] == "idle" and reply["input_mode"] == "text"
    assert reply["progress"] is None
    assert keys == [action_id]
    snap = await c.snapshot()
    assert snap.next == () and snap.values["phase"] == "idle" and snap.values["action"] is None
    assert len(c.eng._vault) == 0


async def test_wrong_pin_three_times_cancels_nothing_moves() -> None:
    c = await at_pin()
    first = await c.pin("11111")
    assert texts(first) == [replies.PIN_WRONG_TEXT]
    assert cards(first) == [{"type": "pin_request", "tries_left": 2}]
    assert first["state"] == "awaiting_pin" and first["input_mode"] == "pin"
    second = await c.pin("22222")
    assert cards(second) == [{"type": "pin_request", "tries_left": 1}]
    assert (await c.snapshot()).interrupts[0].value["tries_left"] == 1
    third = await c.pin("33333")
    assert cards(third) == [{"type": "cancelled", "action": "send_money", "reason": "pin_tries"}]
    assert third["state"] == "idle"
    assert await c.balance() == 50000 and await c.tx_count() == 0
    assert (await c.snapshot()).next == ()
    with pytest.raises(ChatError) as err:
        await c.pin()
    assert (err.value.status, err.value.code) == (409, "NO_PENDING_PIN")


async def test_wrong_then_right_pin_moves_money_once() -> None:
    c = await at_pin()
    keys = record_keys(c.mfs)
    await c.pin("11111")
    reply = await c.pin()
    assert cards(reply, "receipt")
    assert len(set(keys)) == 1 and len(keys) == 2  # same idempotency_key on every try
    assert await c.tx_count() == 1


async def test_balance_changed_execute_fails() -> None:
    c = await at_pin()
    # The balance drops between the confirmation and the PIN.
    await c.mfs.execute_transaction(
        customer_id=CUSTOMER, action="send_money", amount_poisha=48000,
        counterparty_number="01912345670", pin=PIN,
        idempotency_key="0193a1b2-0000-7000-8000-0000000000ff", auto_approved=False,
    )  # fmt: skip
    reply = await c.pin()
    processing = cards(reply, "processing")[0]
    assert processing["steps"][-1]["status"] == "failed"
    assert [s["status"] for s in processing["steps"]] == ["done", "failed"]
    assert replies.execute_failed_text("INSUFFICIENT_BALANCE") in texts(reply)
    assert cards(reply, "cancelled") == [
        {"type": "cancelled", "action": "send_money", "reason": "failed"}
    ]
    assert reply["state"] == "idle" and await c.balance() == 2000
    assert await c.tx_count() == 1  # only the drain


async def test_retry_after_lost_reply_uses_same_key_one_transaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    c = await at_pin()
    action_id = (await c.values())["action_id"]
    keys = record_keys(c.mfs)
    real_get = c.mfs.get_customer
    executed = len(keys)

    async def flaky_get(customer_id: str) -> Any:
        if len(keys) > executed and len(keys) == 1:  # the reply after the first execute
            raise MfsUnavailable()
        return await real_get(customer_id)

    monkeypatch.setattr(c.mfs, "get_customer", flaky_get)
    with pytest.raises(ChatError) as err:
        await c.pin()
    assert (err.value.status, err.value.code) == (503, "MFS_UNAVAILABLE")
    assert (await c.snapshot()).next == ("await_pin",)
    reply = await c.pin()  # the customer retries
    assert cards(reply, "receipt")
    assert keys == [action_id, action_id]
    assert await c.tx_count() == 1 and await c.balance() == 45000


async def test_execute_mfs_unavailable_keeps_pin_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    c = await at_pin()
    await c.pin("11111")  # tries_left 2
    real = c.mfs.execute_transaction

    async def down(**kwargs: Any) -> Any:
        raise MfsUnavailable()

    monkeypatch.setattr(c.mfs, "execute_transaction", down)
    with pytest.raises(ChatError) as err:
        await c.pin()
    assert (err.value.status, err.value.code) == (503, "MFS_UNAVAILABLE")
    snap = await c.snapshot()
    assert snap.next == ("await_pin",)
    assert snap.values["phase"] == "awaiting_pin" and snap.values["tries_left"] == 2
    assert len(c.eng._vault) == 0
    monkeypatch.setattr(c.mfs, "execute_transaction", real)
    reply = await c.pin()
    assert cards(reply, "receipt") and await c.tx_count() == 1


# PIN hygiene and the PIN step guard (R-05, Principle 5)


async def test_pin_never_in_checkpoints_or_logs(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG):
        c = await at_pin()
        await c.pin("54321")  # one wrong try, then the right one
        reply = await c.pin()
    assert cards(reply, "receipt")
    storage = without_numbers(repr(c.eng._saver.storage) + repr(c.eng._saver.writes))
    assert PIN not in storage and "54321" not in storage
    logs = without_numbers(caplog.text)
    assert PIN not in logs and "54321" not in logs
    for record in caplog.records:
        assert PIN not in without_numbers(repr(getattr(record, "fields", None)))
    assert PIN not in without_numbers(repr(reply))


async def test_pin_typed_as_text_gets_the_nag(caplog: pytest.LogCaptureFixture) -> None:
    c = await at_pin()
    with caplog.at_level(logging.DEBUG):
        reply = await c.say(PIN)
    assert texts(reply) == ["Please enter your PIN in the PIN pad, or say cancel."]
    assert reply["state"] == "awaiting_pin" and reply["input_mode"] == "pin"
    assert "execute_transaction" not in c.mfs.calls
    assert (await c.snapshot()).next == ("await_pin",)
    assert PIN not in without_numbers(repr(c.eng._saver.storage) + repr(c.eng._saver.writes))
    assert PIN not in without_numbers(caplog.text)
    # The PIN wait still works afterwards.
    assert cards(await c.pin(), "receipt")


async def test_submit_pin_in_idle_is_409() -> None:
    c = await chat()
    with pytest.raises(ChatError) as err:
        await c.pin()
    assert (err.value.status, err.value.code) == (409, "NO_PENDING_PIN")
    assert len(c.eng._vault) == 0


async def test_cancel_at_pin_moves_nothing() -> None:
    c = await at_pin()
    reply = await c.say("stop")
    assert cards(reply, "cancelled")[0]["reason"] == "user"
    assert "execute_transaction" not in c.mfs.calls


async def test_receipt_then_next_queued_action_starts() -> None:
    script = turn(
        ("start_action", {"action": "send_money", "phrasing": "request",
                          "receiver": "Rafiq Ahmed", "amount": 50}),
        ("start_action", {"action": "mobile_recharge", "phrasing": "request",
                          "use_own_number": True, "amount": 20}),
    )  # fmt: skip
    c = await chat(script)
    await c.say("send 50 to rafiq ahmed and recharge my phone 20")
    await c.say("Confirm")
    reply = await c.pin()
    assert [card["type"] for card in cards(reply)] == ["processing", "receipt", "summary"]
    assert cards(reply, "summary")[0]["action"] == "mobile_recharge"
    assert reply["balance_poisha"] == 45000 and reply["state"] == "awaiting_confirmation"
    snap = await c.snapshot()
    assert snap.next == ("await_confirmation",) and snap.values["queue"] == []


# Auto-approve (R-10)


async def turn_on(mfs: FakeMfsClient, action: str) -> None:
    await mfs.set_auto_approve(CUSTOMER, action, True)  # type: ignore[arg-type]


async def test_auto_approve_command_skips_confirmation() -> None:
    mfs = FakeMfsClient()
    await turn_on(mfs, "send_money")
    c = await chat(
        start("send_money", phrasing="command", receiver="Rafiq Ahmed", amount=50), mfs=mfs
    )
    reply = await c.say("send 50tk to rafiq ahmed")
    summary = cards(reply, "summary")[0]
    assert summary["confirm_skipped"] is True
    assert texts(reply)[0] == (
        "Auto-approve is on for Send money, so I skipped the confirm step. "
        "Your PIN is still needed."
    )
    assert cards(reply, "pin_request") == [{"type": "pin_request", "tries_left": 3}]
    assert reply["state"] == "awaiting_pin" and reply["input_mode"] == "pin"
    snap = await c.snapshot()
    assert snap.next == ("await_pin",) and snap.values["auto_approve"] is True
    done = await c.pin()
    assert cards(done, "receipt")[0]["auto_approved"] is True
    tx = (await mfs.get_transactions(CUSTOMER, 1)).items[0]
    assert tx.auto_approved is True


async def test_auto_approve_on_but_request_confirms() -> None:
    mfs = FakeMfsClient()
    await turn_on(mfs, "send_money")
    c = await chat(start("send_money", receiver="Rafiq Ahmed", amount=50), mfs=mfs)
    reply = await c.say("i want to send 50tk to rafiq ahmed")
    assert cards(reply, "summary")[0]["confirm_skipped"] is False
    assert texts(reply)[0] == replies.CONFIRM_TEXT
    assert (await c.snapshot()).next == ("await_confirmation",)
    await c.say("Confirm")
    assert cards(await c.pin(), "receipt")[0]["auto_approved"] is False


async def test_auto_approve_other_action_only_confirms() -> None:
    mfs = FakeMfsClient()
    await turn_on(mfs, "send_money")
    c = await chat(start("cash_out", phrasing="command", agent="01755000111", amount=100), mfs=mfs)
    reply = await c.say("cash out 100 at 01755000111")
    assert cards(reply, "summary")[0]["confirm_skipped"] is False
    assert (await c.snapshot()).next == ("await_confirmation",)


async def test_auto_approve_two_matches_confirms_after_pick() -> None:
    mfs = FakeMfsClient()
    await turn_on(mfs, "send_money")
    c = await chat(start("send_money", phrasing="command", receiver="rafiq", amount=50), mfs=mfs)
    choose = await c.say("send 50tk to rafiq")
    assert cards(choose, "matches") and choose["state"] == "awaiting_choice"
    reply = await c.say("01812345678")
    assert cards(reply, "summary")[0]["confirm_skipped"] is False
    assert (await c.snapshot()).next == ("await_confirmation",)


async def test_auto_approve_off_command_confirms() -> None:
    c = await chat(start("send_money", phrasing="command", receiver="Rafiq Ahmed", amount=50))
    reply = await c.say("send 50tk to rafiq ahmed")
    assert cards(reply, "summary")[0]["confirm_skipped"] is False
    assert (await c.snapshot()).next == ("await_confirmation",)


async def test_auto_approve_missing_detail_confirms() -> None:
    mfs = FakeMfsClient()
    await turn_on(mfs, "send_money")
    c = await chat(
        start("send_money", phrasing="command", receiver="Rafiq Ahmed"),
        turn(("update_details", {"amount": 50})),
        mfs=mfs,
    )
    await c.say("send money to rafiq ahmed")
    reply = await c.say("50")
    assert cards(reply, "summary")[0]["confirm_skipped"] is False


# Edge conditions


def state(**over: Any) -> Any:
    return {**initial_state("c1", CUSTOMER, "01711234567"), **over}


def test_route_finish_edges() -> None:
    assert routing.route_finish(state(phase="awaiting_pin", tries_left=1, action="x")) == (
        "await_pin"
    )
    assert routing.route_finish(state(phase="awaiting_pin", tries_left=0, action="x")) == "cancel"
    assert routing.route_finish(state(phase="idle", action="x")) == "cancel"  # failed
    assert routing.route_finish(state()) == "next_queued"  # success
