"""T-09 acceptance: action flows on the graph (slot filling, validation, switching, queue,
confirmation interrupt). FakeLLMClient scripts the tool calls; FakeMfsClient; InMemorySaver.
No provider is called."""

import logging
from typing import Any

import pytest
from mcp_client.fake import FakeMfsClient

from ai import replies
from ai.errors import ChatError
from ai.graph import routing
from ai.graph.state import initial_state
from ai.llm import LLMResponse, ToolCall
from ai.llm.fake import FakeLLMClient
from ai.prompts import build_state_block
from ai.service import ChatEngine
from config import AISettings

pytestmark = pytest.mark.anyio

CUSTOMER = "c-nadia"  # 01711234567, balance 500 tk
OWN_NUMBER = "01711234567"
LOG = logging.getLogger("test.flows")
SEND_CHIPS = ["৳50", "৳100", "৳500", "Cancel"]


def turn(*calls: tuple[str, dict[str, Any]]) -> LLMResponse:
    return LLMResponse(
        text=None,
        tool_calls=[ToolCall(id=f"t{i}", name=n, arguments=a) for i, (n, a) in enumerate(calls)],
        finish_reason="tool_calls",
        usage=None,
    )


def start(action: str, phrasing: str = "request", **slots: Any) -> LLMResponse:
    return turn(("start_action", {"action": action, "phrasing": phrasing, **slots}))


def update(**slots: Any) -> LLMResponse:
    return turn(("update_details", slots))


class Chat:
    def __init__(self, script: list[LLMResponse], mfs: FakeMfsClient | None = None) -> None:
        self.mfs = mfs or FakeMfsClient()
        self.model = FakeLLMClient(script)
        settings = AISettings(llm_provider="anthropic", anthropic_api_key="x")
        self.eng = ChatEngine(settings, self.mfs, self.model, LOG)
        self.cid = ""

    async def open(self) -> "Chat":
        self.cid = (await self.eng.start_conversation(CUSTOMER))["conversation_id"]
        return self

    async def say(self, text: str = "...") -> dict[str, Any]:
        return await self.eng.handle_message(self.cid, text)

    async def snapshot(self) -> Any:
        return await self.eng._graph.aget_state({"configurable": {"thread_id": self.cid}})

    async def values(self) -> dict[str, Any]:
        return (await self.snapshot()).values


async def chat(*script: LLMResponse, mfs: FakeMfsClient | None = None) -> Chat:
    return await Chat(list(script), mfs).open()


def texts(reply: dict[str, Any]) -> list[str]:
    return [m["text"] for m in reply["messages"]]


def cards(reply: dict[str, Any], kind: str | None = None) -> list[dict[str, Any]]:
    found = [m["card"] for m in reply["messages"] if m["card"]]
    return [c for c in found if kind is None or c["type"] == kind]


# Slot filling (R-04)


async def test_asks_receiver_then_amount() -> None:
    c = await chat(start("send_money"), update(receiver="Rafiq Ahmed"))
    first = await c.say("i want to send money")
    assert texts(first) == ["To whom? Type a name or number."]
    assert first["state"] == "collecting"
    assert first["progress"] == {
        "action": "send_money",
        "steps": [
            {"key": "receiver", "label": "Receiver", "done": False},
            {"key": "amount", "label": "Amount", "done": False},
            {"key": "confirm", "label": "Confirm", "done": False},
        ],
    }
    second = await c.say("Rafiq Ahmed")
    assert texts(second)[-1].endswith("How much?")
    assert "Rafiq Ahmed (01812345678)" in texts(second)[-1]
    assert second["suggestions"] == SEND_CHIPS
    assert [s["done"] for s in second["progress"]["steps"]] == [True, False, False]


async def test_several_details_at_once_go_straight_to_summary() -> None:
    c = await chat(start("send_money"), update(receiver="Rafiq Ahmed", amount=100))
    await c.say("send money")
    reply = await c.say("rafiq ahmed, 100tk")
    assert not any("How much?" in t for t in texts(reply))
    summary = cards(reply, "summary")[0]
    assert summary["counterparty"] == {
        "name": "Rafiq Ahmed",
        "number": "01812345678",
        "operator": None,
    }
    assert summary["amount_poisha"] == 10000 and summary["fee_poisha"] == 0
    assert summary["total_poisha"] == 10000 and summary["balance_after_poisha"] == 40000
    assert summary["confirm_skipped"] is False
    assert texts(reply)[-1] == "Should I confirm the payment?"
    assert reply["suggestions"] == ["Confirm", "Change amount", "Cancel"]
    assert reply["state"] == "awaiting_confirmation"
    assert reply["progress"]["steps"][-1] == {"key": "confirm", "label": "Confirm", "done": False}


async def test_several_matches_then_pick_by_number_without_llm() -> None:
    c = await chat(start("send_money", receiver="rafiq"))
    reply = await c.say("send money to rafiq")
    matches = cards(reply, "matches")[0]
    assert [i["name"] for i in matches["items"]] == ["Rafiq Ahmed", "Rafiq Hasan"]
    assert matches["items"][0] == {
        "customer_id": "c-rafiq-ahmed",
        "name": "Rafiq Ahmed",
        "number": "01812345678",
    }
    assert reply["state"] == "awaiting_choice"
    calls = len(c.model.requests)
    picked = await c.say("01812345678")
    assert len(c.model.requests) == calls  # pre_route pick, no LLM call
    assert texts(picked)[-1].endswith("How much?")
    assert (await c.values())["slots"]["number"] == "01812345678"


async def test_pick_by_exact_full_name() -> None:
    c = await chat(start("send_money", receiver="rafiq", amount=50))
    await c.say("send 50 to rafiq")
    reply = await c.say("rafiq hasan")
    assert len(c.model.requests) == 1
    assert cards(reply, "summary")[0]["counterparty"]["number"] == "01912345670"


async def test_receiver_no_account_and_self() -> None:
    c = await chat(start("send_money", receiver="Karim"), update(receiver=OWN_NUMBER))
    reply = await c.say("send money to karim")
    assert cards(reply, "no_account") == [{"type": "no_account", "query": "Karim"}]
    assert texts(reply) == ["This receiver has no bkash account", "To whom? Type a name or number."]
    again = await c.say(OWN_NUMBER)
    assert texts(again) == ["You can't send money to yourself.", "To whom? Type a name or number."]
    assert again["state"] == "collecting"


async def test_receiver_invalid_number() -> None:
    c = await chat(start("send_money", receiver="0181234"))
    reply = await c.say("send to 0181234")
    assert texts(reply)[0] == "That number is not valid. It must be 11 digits starting with 01."


async def test_amount_validation() -> None:
    c = await chat(
        start("send_money", receiver="Rafiq Ahmed", amount=5),
        update(amount=50.5),
        update(amount=600),
    )
    low = await c.say("send 5 to rafiq ahmed")
    assert "10tk" in texts(low)[0] and "25,000tk" in texts(low)[0]
    assert texts(low)[-1].endswith("How much?")
    fraction = await c.say("50.5")
    assert texts(fraction)[0] == "Whole taka only."
    too_much = await c.say("600")
    assert texts(too_much)[0].startswith("Your balance is too low")
    assert "500 tk" in texts(too_much)[0]


async def test_three_invalid_details_cancel() -> None:
    c = await chat(
        start("send_money", receiver="Karim"), update(receiver="Karim"), update(amount=5)
    )
    await c.say("send to karim")
    await c.say("karim")
    reply = await c.say("5")
    assert cards(reply, "cancelled") == [
        {"type": "cancelled", "action": "send_money", "reason": "invalid_details"}
    ]
    assert reply["state"] == "idle" and reply["progress"] is None
    state = await c.values()
    assert state["action"] is None and state["slots"] == {} and state["invalid_streak"] == 0


async def test_valid_detail_resets_streak() -> None:
    c = await chat(
        start("send_money", receiver="Karim"),
        update(receiver="Karim"),
        update(receiver="Rafiq Ahmed"),
        update(amount=5),
    )
    for text in ("a", "b", "c", "d"):
        reply = await c.say(text)
    assert reply["state"] == "collecting" and not cards(reply, "cancelled")
    assert (await c.values())["invalid_streak"] == 1


async def test_cash_out_agent_rules() -> None:
    c = await chat(
        start("cash_out", agent="01812345678"),
        update(agent="01799999999"),
        update(agent="01755000111"),
    )
    customer = await c.say("cash out at 01812345678")
    assert texts(customer)[0] == (
        "That number is a customer, not an agent. Try Send money instead."
    )
    assert texts(customer)[-1] == "Which agent? Type the agent number."
    assert customer["suggestions"] == ["Mirpur Telecom", "Cancel"]
    unknown = await c.say("01799999999")
    assert texts(unknown)[0] == "Agent not found."
    found = await c.say("01755000111")
    assert texts(found)[-1].endswith("How much?")
    assert found["suggestions"] == ["৳500", "৳1000", "৳2000", "Cancel"]


async def test_cash_out_summary_has_fee() -> None:
    c = await chat(start("cash_out", "command", agent="01755000111", amount=100))
    reply = await c.say("cash out 100 at 01755000111")
    summary = cards(reply, "summary")[0]
    assert summary["fee_poisha"] == 185 and summary["total_poisha"] == 10185


async def test_recharge_own_number_never_asked() -> None:
    c = await chat(start("mobile_recharge", use_own_number=True, amount=50))
    reply = await c.say("recharge my phone 50")
    assert not any("Which number" in t for t in texts(reply))
    summary = cards(reply, "summary")[0]
    assert summary["counterparty"] == {
        "name": None,
        "number": OWN_NUMBER,
        "operator": "Grameenphone",
    }


async def test_recharge_invalid_phone() -> None:
    c = await chat(start("mobile_recharge"), update(phone_number="0121234567"))
    asked = await c.say("top up a phone")
    assert texts(asked) == ["Which number should I recharge?"]
    reply = await c.say("0121234567")
    assert texts(reply) == ["That number is not valid.", "Which number should I recharge?"]


# Confirmation (R-05)


async def send_summary(*more: LLMResponse) -> tuple[Chat, dict[str, Any]]:
    c = await chat(start("send_money", receiver="Rafiq Ahmed", amount=50), *more)
    return c, await c.say("send 50 to rafiq ahmed")


async def test_confirmation_is_a_real_interrupt_and_resumes() -> None:
    c, summary = await send_summary()
    assert cards(summary, "summary")
    snap = await c.snapshot()
    assert snap.next == ("await_confirmation",)
    assert snap.interrupts[0].value == {
        "kind": "confirmation",
        "action_id": snap.values["action_id"],
    }
    assert snap.values["slots"]["amount_taka"] == 50
    calls = len(c.model.requests)
    pin = await c.say("Confirm")
    assert len(c.model.requests) == calls  # resumed in await_confirmation: no interpret
    assert cards(pin) == [{"type": "pin_request", "tries_left": 3}]
    assert pin["input_mode"] == "pin" and pin["state"] == "awaiting_pin"
    assert pin["progress"]["steps"][-1]["done"] is True
    after = await c.values()
    assert after["slots"]["receiver"] == "Rafiq Ahmed" and after["tries_left"] == 3
    assert (await c.snapshot()).next == ("await_pin",)


async def test_update_during_confirmation_shows_new_summary() -> None:
    c, _ = await send_summary(update(amount=100))
    action_id = (await c.values())["action_id"]
    reply = await c.say("actually make it 100")
    assert cards(reply, "summary")[0]["amount_poisha"] == 10000
    snap = await c.snapshot()
    assert snap.next == ("await_confirmation",)
    assert snap.values["action_id"] == action_id  # same action, same idempotency key
    assert snap.values["one_shot"] is False


async def test_no_cancels_without_execute() -> None:
    c, _ = await send_summary()
    reply = await c.say("no")
    assert cards(reply, "cancelled") == [
        {"type": "cancelled", "action": "send_money", "reason": "user"}
    ]
    assert texts(reply) == ["Cancelled. Nothing was sent."]
    assert reply["state"] == "idle"
    assert "execute_transaction" not in c.mfs.calls
    assert (await c.snapshot()).next == ()


async def test_model_no_during_confirmation_cancels() -> None:
    c, _ = await send_summary(turn(("answer_yes_no", {"answer": "no"})))
    reply = await c.say("nah forget it")
    assert cards(reply, "cancelled")[0]["reason"] == "user"


async def test_read_only_during_confirmation_keeps_the_interrupt() -> None:
    c, _ = await send_summary(turn(("show_balance", {})))
    reply = await c.say("what's my balance first?")
    assert [card["type"] for card in cards(reply)] == ["balance", "summary"]
    assert (await c.snapshot()).next == ("await_confirmation",)
    pin = await c.say("ok")
    assert cards(pin, "pin_request")


async def test_one_shot_only_when_everything_came_first_time() -> None:
    c, _ = await send_summary()
    assert (await c.values())["one_shot"] is True
    c2 = await chat(start("send_money", receiver="Rafiq Ahmed"), update(amount=50))
    await c2.say("send to rafiq ahmed")
    await c2.say("50")
    assert (await c2.values())["one_shot"] is False


# Switching and chaining (R-03)


async def test_switch_yes_drops_current_and_starts_new() -> None:
    c = await chat(start("send_money"), start("cash_out"))
    await c.say("send money")
    ask = await c.say("cash out instead")
    assert texts(ask) == ["You're in the middle of Send money. Drop it and start Cash out?"]
    assert ask["state"] == "awaiting_switch"
    calls = len(c.model.requests)
    reply = await c.say("yes")
    assert len(c.model.requests) == calls
    assert cards(reply, "cancelled") == [
        {"type": "cancelled", "action": "send_money", "reason": "switched"}
    ]
    assert texts(reply)[-1] == "Which agent? Type the agent number."
    state = await c.values()
    assert state["action"] == "cash_out" and state["held_action"] is None


async def test_switch_no_repeats_pending_question() -> None:
    c = await chat(start("send_money", receiver="Rafiq Ahmed"), start("cash_out"))
    await c.say("send to rafiq ahmed")
    await c.say("cash out")
    reply = await c.say("no")
    assert texts(reply)[-1].endswith("How much?")
    assert reply["state"] == "collecting"
    assert (await c.values())["action"] == "send_money"


async def test_switch_no_during_confirmation_returns_to_interrupt() -> None:
    c, _ = await send_summary(start("cash_out"))
    await c.say("cash out instead")
    assert (await c.snapshot()).next == ()
    reply = await c.say("no")
    assert cards(reply, "summary")
    assert (await c.snapshot()).next == ("await_confirmation",)


async def test_two_actions_one_message_then_cancel_clears_queue() -> None:
    c = await chat(
        turn(
            ("show_balance", {}),
            ("start_action", {"action": "send_money", "phrasing": "request", "receiver": "Rafiq Ahmed"}),
        ),
        turn(("cancel_action", {})),
    )  # fmt: skip
    reply = await c.say("check balance and send money to rafiq ahmed")
    assert texts(reply)[0].startswith("I'll do these one at a time")
    assert "1. Check your balance, 2. Send money" in texts(reply)[0]
    assert cards(reply)[0]["type"] == "balance"
    assert texts(reply)[-1].endswith("How much?")
    done = await c.say("cancel")
    assert texts(done) == ["Cancelled. Nothing was sent."]
    assert (await c.values())["queue"] == []


async def test_queued_action_starts_when_current_ends() -> None:
    c = await chat(
        turn(
            ("start_action", {"action": "send_money", "phrasing": "request", "receiver": "Karim"}),
            ("start_action", {"action": "mobile_recharge", "phrasing": "request", "use_own_number": True, "amount": 50}),
        ),
        update(receiver="Karim"),
        update(receiver="Karim"),
    )  # fmt: skip
    first = await c.say("send to karim and recharge my phone 50")
    assert texts(first)[0] == "I'll do these one at a time: 1. Send money, 2. Mobile recharge."
    assert len((await c.values())["queue"]) == 1
    await c.say("karim")
    reply = await c.say("karim")
    assert cards(reply, "cancelled")[0]["reason"] == "invalid_details"
    assert cards(reply, "summary")[0]["action"] == "mobile_recharge"
    state = await c.values()
    assert state["queue"] == [] and state["action"] == "mobile_recharge"


# State hygiene and errors


async def test_mfs_down_leaves_state_unchanged() -> None:
    c = await chat(start("send_money"), update(receiver="Rafiq Ahmed"))
    await c.say("send money")
    before = await c.values()
    c.mfs.unavailable = True
    with pytest.raises(ChatError) as err:
        await c.say("rafiq ahmed")
    assert err.value.code == "MFS_UNAVAILABLE"
    after = await c.values()
    for key in ("phase", "slots", "action_id", "invalid_streak", "history"):
        assert after[key] == before[key]


async def test_state_is_json_types() -> None:
    import json

    c, _ = await send_summary()
    json.dumps(await c.values())


def test_action_id_is_uuid7() -> None:
    import uuid

    import uuid_utils

    assert uuid.UUID(str(uuid_utils.uuid7())).version == 7


async def test_action_id_created_at_start() -> None:
    import uuid

    c = await chat(start("send_money"))
    await c.say("send money")
    assert uuid.UUID((await c.values())["action_id"]).version == 7


# Edge conditions added by T-09


def state(**over: Any) -> dict[str, Any]:
    return {**initial_state("c1", CUSTOMER, OWN_NUMBER), **over}


def test_route_dispatch_resumes_active_action() -> None:
    active = state(action="send_money", phase="collecting")
    assert routing.route_dispatch(active) == "fill_slots"
    asked = state(action="send_money", phase="collecting", turn=[replies.progress(None, {}, False)])
    assert routing.route_dispatch(asked) == "reply"
    assert routing.route_dispatch(state(action="send_money", phase="awaiting_switch")) == "clarify"


def test_route_after_handler_resume_and_queue() -> None:
    assert routing.route_after_handler(state(action="cash_out", phase="collecting")) == "dispatch"
    queued = state(action="cash_out", phase="awaiting_switch", queue=[{"name": "start_action"}])
    assert routing.route_after_handler(queued) == "reply"


def test_route_apply_yes_no_cases() -> None:
    cancel = state(phase="awaiting_confirmation", intents=[{"name": "cancel_action"}])
    assert routing.route_apply_yes_no(cancel) == "cancel"
    restored = state(action="send_money", phase="collecting")
    assert routing.route_apply_yes_no(restored) == "start_or_switch"
    waiting = state(action="send_money", phase="awaiting_switch", held_action={"arguments": {}})
    assert routing.route_apply_yes_no(waiting) == "reply"


def test_state_block_shows_only_customer_values() -> None:
    block = build_state_block(
        state(
            action="send_money",
            phase="collecting",
            slots={"receiver": "Rafiq Ahmed", "account_id": "c-rafiq-ahmed", "number": "x"},
        )
    )
    assert "filled: receiver=Rafiq Ahmed" in block and "asking: amount" in block
    assert "c-rafiq-ahmed" not in block


# Confirmation consent and Change amount (T-19, H-001)


@pytest.mark.parametrize("words", [["sure, go ahead"], ["Yes please!"], ["OK."], ["  Go   ahead "]])
async def test_plain_confirm_words_need_no_llm(words: list[str]) -> None:
    c, _ = await send_summary()
    calls = len(c.model.requests)
    for text in words:
        reply = await c.say(text)
    assert cards(reply) == [{"type": "pin_request", "tries_left": 3}]
    assert len(c.model.requests) == calls
    assert (await c.snapshot()).next == ("await_pin",)


@pytest.mark.parametrize("text", ["Nope.", "no thanks", "dont"])
async def test_plain_no_words_cancel(text: str) -> None:
    c, _ = await send_summary()
    reply = await c.say(text)
    assert cards(reply, "cancelled")[0]["reason"] == "user"
    assert "execute_transaction" not in c.mfs.calls


async def test_model_yes_reprompts_without_summary_or_pin() -> None:
    c, _ = await send_summary(turn(("answer_yes_no", {"answer": "yes"})))
    calls = len(c.model.requests)
    reply = await c.say("alright then")
    assert len(c.model.requests) == calls + 1  # not a confirm word: interpreted
    assert texts(reply) == ['To confirm the payment, tap Confirm or type "confirm".']
    assert reply["suggestions"] == ["Confirm", "Change amount", "Cancel"]
    assert not cards(reply, "summary") and not cards(reply, "pin_request")
    assert reply["state"] == "awaiting_confirmation" and reply["input_mode"] == "text"
    snap = await c.snapshot()
    assert snap.next == ("await_confirmation",)
    assert snap.values["history"][-1]["text"] == replies.CONSENT_TEXT
    pin = await c.say("Confirm")
    assert cards(pin) == [{"type": "pin_request", "tries_left": 3}]


async def test_model_no_at_summary_cancels_without_execute() -> None:
    c, _ = await send_summary(turn(("answer_yes_no", {"answer": "no"})))
    reply = await c.say("hmm actually not now")
    assert cards(reply, "cancelled") == [
        {"type": "cancelled", "action": "send_money", "reason": "user"}
    ]
    assert "execute_transaction" not in c.mfs.calls


async def test_change_amount_asks_only_the_amount() -> None:
    c, _ = await send_summary(update(amount=100))
    action_id = (await c.values())["action_id"]
    calls = len(c.model.requests)
    reply = await c.say("Change amount")
    assert len(c.model.requests) == calls  # no LLM call
    assert texts(reply) == ["How much?"]
    assert reply["suggestions"] == SEND_CHIPS
    assert reply["state"] == "collecting"
    values = await c.values()
    assert values["phase"] == "collecting" and values["one_shot"] is False
    assert values["slots"]["receiver"] == "Rafiq Ahmed" and "amount_taka" not in values["slots"]
    assert (await c.snapshot()).next == ()
    summary = await c.say("100")
    card = cards(summary, "summary")[0]
    assert card["amount_poisha"] == 10000 and card["counterparty"]["name"] == "Rafiq Ahmed"
    assert (await c.values())["action_id"] == action_id


async def test_change_amount_turns_off_auto_approve() -> None:
    mfs = FakeMfsClient()
    await mfs.set_auto_approve(CUSTOMER, "send_money", True)
    c = await chat(update(amount=100), mfs=mfs)
    # "Send 50 to Rafiq Ahmed" with auto-approve on, held at the summary (fixture input).
    cfg = {"configurable": {"thread_id": c.cid}}
    held = {
        "phase": "awaiting_confirmation",
        "action": "send_money",
        "action_id": "0193a1b2-0000-7000-8000-000000000001",
        "phrasing": "command",
        "one_shot": True,
        "auto_approve": False,
        "slots": {"receiver": "Rafiq Ahmed", "account_id": "c-rafiq-ahmed",
                  "name": "Rafiq Ahmed", "number": "01812345678", "operator": None,
                  "amount_taka": 50},
        "quote": {"fee_poisha": 0, "total_poisha": 5000, "balance_poisha": 50000,
                  "balance_after_poisha": 45000, "sufficient": True},
    }  # fmt: skip
    await c.eng._graph.aupdate_state(cfg, held, as_node="decide_confirm")
    await c.eng._graph.ainvoke(None, cfg)
    assert (await c.snapshot()).next == ("await_confirmation",)
    asked = await c.say("Change amount")
    assert texts(asked) == ["How much?"]
    values = await c.values()
    assert values["one_shot"] is False and values["auto_approve"] is False
    summary = await c.say("100")
    card = cards(summary, "summary")[0]
    assert card["confirm_skipped"] is False and card["amount_poisha"] == 10000
    assert (await c.snapshot()).next == ("await_confirmation",)  # confirmation required


async def test_long_yes_sentence_goes_to_interpret() -> None:
    c, _ = await send_summary(turn(("answer_yes_no", {"answer": "yes"})))
    calls = len(c.model.requests)
    reply = await c.say("yes go ahead and send it")
    assert len(c.model.requests) == calls + 1
    assert not cards(reply, "pin_request")
    assert (await c.snapshot()).next == ("await_confirmation",)


def test_normalise_and_word_lists() -> None:
    assert routing.normalized("  Sure,  go ahead!! ") == "sure go ahead"
    assert routing.normalized("OK.") in routing.YES_WORDS
    assert routing.normalized("No thanks.") in routing.NO_WORDS
    assert routing.normalized("Change amount") == routing.CHANGE_AMOUNT
    assert routing.normalized("yes go ahead and send it") not in routing.YES_WORDS


def test_route_apply_yes_no_consent_reprompt() -> None:
    reprompt = state(
        action="send_money",
        phase="awaiting_confirmation",
        turn=[replies.message(replies.CONSENT_TEXT)],
    )
    assert routing.route_apply_yes_no(reprompt) == "await_confirmation"


def test_no_path_from_apply_yes_no_to_prepare_pin() -> None:
    c = Chat([])
    edges = c.eng._graph.get_graph().edges
    pairs = {(e.source, e.target) for e in edges}
    assert ("apply_yes_no", "prepare_pin") not in pairs
    assert ("apply_yes_no", "await_confirmation") in pairs
    assert ("await_confirmation", "fill_slots") in pairs
    # prepare_pin is entered only from decide_confirm and await_confirmation.
    assert {s for s, t in pairs if t == "prepare_pin"} == {"decide_confirm", "await_confirmation"}
