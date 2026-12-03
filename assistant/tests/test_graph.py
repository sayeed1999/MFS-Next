"""T-18 acceptance: the assistant_chat graph, checkpointer, interrupts, registry, PinVault.
FakeLLMClient + FakeMfsClient + InMemorySaver. No provider is called."""

import asyncio
import logging
import re
import time
from pathlib import Path
from typing import Any

import pytest
from mcp_client import MfsUnavailable
from mcp_client.fake import FakeMfsClient

from ai import replies
from ai.errors import ChatError
from ai.graph import routing
from ai.graph.builder import NODE_NAMES
from ai.graph.pin_vault import PinTicketError, PinVault
from ai.graph.state import initial_state
from ai.llm import LLMResponse, ToolCall
from ai.llm.fake import FakeLLMClient
from ai.service import ChatEngine
from config import AISettings

pytestmark = pytest.mark.anyio

CUSTOMER = "c-nadia"
LOG = logging.getLogger("test.graph")
ROOT = Path(__file__).resolve().parents[1]

CONTRACT_NODES = {
    "ingest", "pre_route", "interpret", "dispatch", "read_only", "help", "clarify",
    "start_or_switch", "fill_slots", "apply_yes_no", "cancel", "decide_confirm",
    "await_confirmation", "prepare_pin", "await_pin", "execute", "finish", "next_queued",
    "reply",
}  # fmt: skip


def turn(*calls: tuple[str, dict[str, Any]]) -> LLMResponse:
    return LLMResponse(
        text=None,
        tool_calls=[ToolCall(id=f"t{i}", name=n, arguments=a) for i, (n, a) in enumerate(calls)],
        finish_reason="tool_calls",
        usage=None,
    )


HELP = turn(("show_help", {"reason": "greeting"}))


def engine(script: list, mfs: FakeMfsClient | None = None) -> tuple[ChatEngine, FakeLLMClient]:
    model = FakeLLMClient(script)
    settings = AISettings(llm_provider="anthropic", anthropic_api_key="x")
    return ChatEngine(settings, mfs or FakeMfsClient(), model, LOG), model


def cfg(conversation_id: str) -> dict[str, Any]:
    return {"configurable": {"thread_id": conversation_id}}


async def new_conversation(eng: ChatEngine) -> str:
    return (await eng.start_conversation(CUSTOMER))["conversation_id"]


async def interrupt_at(eng: ChatEngine, cid: str, node: str, **values: Any) -> None:
    """Fixture graph input: put the thread just before `node` and run it to its interrupt."""
    as_node = {"await_confirmation": "decide_confirm", "await_pin": "prepare_pin"}[node]
    await eng._graph.aupdate_state(cfg(cid), values, as_node=as_node)
    await eng._graph.ainvoke(None, cfg(cid))


PENDING_SEND = {
    "action": "send_money",
    "action_id": "0193a1b2-0000-7000-8000-000000000001",
    "slots": {
        "receiver": "Rafiq Ahmed",
        "account_id": "c-rafiq-ahmed",
        "name": "Rafiq Ahmed",
        "number": "01812345678",
        "operator": None,
        "amount_taka": 50,
    },
    "quote": {
        "fee_poisha": 0,
        "total_poisha": 5000,
        "balance_poisha": 50000,
        "balance_after_poisha": 45000,
        "sufficient": True,
    },
    "auto_approve": False,
}


# Topology


def test_graph_has_exactly_the_contract_nodes() -> None:
    eng, _ = engine([])
    drawn = eng._graph.get_graph()
    assert set(drawn.nodes) - {"__start__", "__end__"} == CONTRACT_NODES
    assert set(NODE_NAMES) == CONTRACT_NODES


def test_execute_only_reachable_from_await_pin() -> None:
    eng, _ = engine([])
    edges = eng._graph.get_graph().edges
    assert {e.source for e in edges if e.target == "execute"} == {"await_pin"}
    assert {(e.source, e.target) for e in edges if e.source == "execute"} == {("execute", "finish")}


def test_execute_has_no_retry_policy() -> None:
    eng, _ = engine([])
    assert not eng._graph.nodes["execute"].retry_policy


def test_contract_edges_present() -> None:
    eng, _ = engine([])
    pairs = {(e.source, e.target) for e in eng._graph.get_graph().edges}
    expected = {
        ("__start__", "ingest"),
        ("ingest", "pre_route"),
        ("interpret", "dispatch"),
        ("prepare_pin", "await_pin"),
        ("cancel", "next_queued"),
        ("reply", "__end__"),
        *(("pre_route", t) for t in routing.PRE_ROUTE_PATHS),
        *(("dispatch", t) for t in routing.DISPATCH_PATHS),
        *((h, t) for h in ("read_only", "help", "clarify") for t in routing.AFTER_HANDLER_PATHS),
        *(("fill_slots", t) for t in routing.FILL_SLOTS_PATHS),
        *(("await_confirmation", t) for t in routing.AWAIT_CONFIRMATION_PATHS),
        *(("await_pin", t) for t in routing.AWAIT_PIN_PATHS),
        *(("finish", t) for t in routing.FINISH_PATHS),
    }
    assert expected <= pairs


# Edge conditions (routing functions)


def state(**over: Any) -> dict[str, Any]:
    return {**initial_state("c1", CUSTOMER, "01712345678"), **over}


def intent(name: str) -> dict[str, Any]:
    return {"name": name, "arguments": {}}


@pytest.mark.parametrize(
    ("over", "target"),
    [
        ({"phase": "awaiting_switch", "user_text": " Yes "}, "apply_yes_no"),
        ({"phase": "awaiting_switch", "user_text": "stop"}, "apply_yes_no"),
        ({"phase": "awaiting_switch", "user_text": "Yes please!"}, "apply_yes_no"),
        ({"phase": "awaiting_switch", "user_text": "yes go ahead and send it"}, "interpret"),
        ({"phase": "awaiting_choice", "user_text": "01812345678"}, "fill_slots"),
        (
            {"phase": "awaiting_choice", "user_text": "rafiq ahmed", "choices": [{"name": "Rafiq Ahmed"}]},
            "fill_slots",
        ),
        ({"phase": "awaiting_choice", "user_text": "rafiq"}, "interpret"),
        ({"phase": "awaiting_pin", "user_text": "12345"}, "reply"),
        ({"phase": "idle", "user_text": "yes"}, "interpret"),
    ],
)  # fmt: skip
def test_route_pre_route(over: dict[str, Any], target: str) -> None:
    assert routing.route_pre_route(state(**over)) == target


@pytest.mark.parametrize(("name", "target"), list(routing.DISPATCH_TARGETS.items()))
def test_route_dispatch_by_tool(name: str, target: str) -> None:
    assert routing.route_dispatch(state(intents=[intent(name)])) == target


def test_route_dispatch_without_intents() -> None:
    assert routing.route_dispatch(state()) == "clarify"
    assert routing.route_dispatch(state(turn=[replies.message("x")])) == "reply"


def test_route_after_handler() -> None:
    assert routing.route_after_handler(state(intents=[intent("show_help")])) == "dispatch"
    assert routing.route_after_handler(state(queue=[{"action": "cash_out"}])) == "next_queued"
    assert routing.route_after_handler(state()) == "reply"


def test_route_action_edges() -> None:
    assert routing.route_start_or_switch(state(action="cash_out", phase="collecting")) == (
        "fill_slots"
    )
    assert routing.route_start_or_switch(state(action="cash_out", phase="awaiting_switch")) == (
        "reply"
    )
    assert routing.route_apply_yes_no(state(held_action={"action": "cash_out"})) == (
        "start_or_switch"
    )
    assert routing.route_apply_yes_no(state()) == "reply"
    assert routing.route_fill_slots(state(invalid_streak=3)) == "cancel"
    assert routing.route_fill_slots(state(action="cash_out", phase="collecting")) == "dispatch"
    assert routing.route_fill_slots(state(action="cash_out", phase="idle")) == "decide_confirm"
    assert routing.route_decide_confirm(state(auto_approve=True)) == "prepare_pin"
    assert routing.route_decide_confirm(state()) == "await_confirmation"


def test_route_pay_edges() -> None:
    assert routing.route_finish(state(phase="awaiting_pin", tries_left=2)) == "await_pin"
    assert routing.route_finish(state(phase="awaiting_pin", tries_left=0, action="x")) == "cancel"
    assert routing.route_finish(state()) == "next_queued"
    assert routing.route_next_queued(state(intents=[intent("start_action")])) == ("start_or_switch")
    assert routing.route_next_queued(state()) == "reply"


# Checkpointed memory


async def test_second_message_sees_first_history() -> None:
    eng, model = engine([HELP, turn(("show_balance", {}))])
    cid = await new_conversation(eng)
    await eng.handle_message(cid, "hi")
    first = (await eng._graph.aget_state(cfg(cid))).values
    assert [h["role"] for h in first["history"]] == ["user", "assistant"]
    assert first["history"][0]["text"] == "hi"

    reply = await eng.handle_message(cid, "balance?")
    snap = await eng._graph.aget_state(cfg(cid))
    assert snap.values["phase"] == "idle" and reply["state"] == "idle"
    assert snap.next == ()
    assert [h["text"] for h in snap.values["history"]][:2] == [
        "hi",
        first["history"][1]["text"],
    ]
    sent = [m.text for m in model.requests[1]["messages"]]
    assert sent == ["hi", first["history"][1]["text"], "balance?"]


async def test_history_keeps_last_six_turns() -> None:
    eng, _ = engine([HELP] * 8)
    cid = await new_conversation(eng)
    for i in range(8):
        await eng.handle_message(cid, f"msg {i}")
    history = (await eng._graph.aget_state(cfg(cid))).values["history"]
    assert len(history) == 12 and history[0]["text"] == "msg 2"


# Interrupts and resume


async def test_interrupted_thread_is_resumed_not_rerun() -> None:
    eng, model = engine([HELP])
    cid = await new_conversation(eng)
    await interrupt_at(
        eng, cid, "await_confirmation", phase="awaiting_confirmation", **PENDING_SEND
    )
    snap = await eng._graph.aget_state(cfg(cid))
    assert snap.next == ("await_confirmation",)
    assert snap.interrupts[0].value == {
        "kind": "confirmation",
        "action_id": PENDING_SEND["action_id"],
    }

    reply = await eng.handle_message(cid, "yes")
    assert model.requests == []  # resumed inside await_confirmation: no interpret, no ingest
    assert [m["text"] for m in reply["messages"]] == [replies.PIN_REQUEST_TEXT]
    after = await eng._graph.aget_state(cfg(cid))
    assert after.next == ("await_pin",) and after.values["phase"] == "awaiting_pin"
    assert after.values["history"][-2:] == [
        {"role": "user", "text": "yes"},
        {"role": "assistant", "text": replies.PIN_REQUEST_TEXT},
    ]
    # Text while the PIN is pending is resumed inside await_pin, never interpreted.
    await eng.handle_message(cid, "cancel")
    assert model.requests == []
    # The next message is a fresh run through interpret.
    await eng.handle_message(cid, "hi")
    assert len(model.requests) == 1


async def test_await_pin_interrupt_payload_and_text() -> None:
    eng, model = engine([])
    cid = await new_conversation(eng)
    await interrupt_at(eng, cid, "await_pin", phase="awaiting_pin", tries_left=3, **PENDING_SEND)
    snap = await eng._graph.aget_state(cfg(cid))
    assert snap.next == ("await_pin",)
    assert snap.interrupts[0].value == {
        "kind": "pin",
        "action_id": PENDING_SEND["action_id"],
        "tries_left": 3,
    }

    nag = await eng.handle_message(cid, "send it now")
    assert [m["text"] for m in nag["messages"]] == [replies.PIN_HINT_TEXT]
    assert nag["input_mode"] == "pin" and nag["state"] == "awaiting_pin"
    assert (await eng._graph.aget_state(cfg(cid))).next == ("await_pin",)

    done = await eng.handle_message(cid, "Cancel")
    assert done["state"] == "idle"
    assert (await eng._graph.aget_state(cfg(cid))).next == ()
    assert model.requests == []


async def test_submit_pin_resumes_without_pin_in_state() -> None:
    mfs = FakeMfsClient()
    eng, model = engine([], mfs)
    cid = await new_conversation(eng)
    await interrupt_at(eng, cid, "await_pin", phase="awaiting_pin", tries_left=3, **PENDING_SEND)
    reply = await eng.submit_pin(cid, "98765")  # wrong PIN (T-10: execute is real)
    assert [m["text"] for m in reply["messages"]] == [replies.PIN_WRONG_TEXT]
    assert mfs.calls.count("execute_transaction") == 1
    assert (await eng._graph.aget_state(cfg(cid))).next == ("await_pin",)
    assert len(eng._vault) == 0 and model.requests == []
    async for item in eng._saver.alist(cfg(cid)):
        assert "98765" not in repr(item.checkpoint) + repr(item.pending_writes)


async def test_submit_pin_errors() -> None:
    eng, _ = engine([HELP])
    cid = await new_conversation(eng)
    with pytest.raises(ChatError) as err:
        await eng.submit_pin(cid, "12345")
    assert (err.value.status, err.value.code) == (409, "NO_PENDING_PIN")
    await eng.handle_message(cid, "hi")
    with pytest.raises(ChatError) as err:
        await eng.submit_pin(cid, "12345")
    assert (err.value.status, err.value.code) == (409, "NO_PENDING_PIN")
    await interrupt_at(
        eng, cid, "await_confirmation", phase="awaiting_confirmation", **PENDING_SEND
    )
    with pytest.raises(ChatError) as err:  # a confirmation is pending, not a PIN
        await eng.submit_pin(cid, "12345")
    assert err.value.status == 409
    with pytest.raises(ChatError) as err:
        await eng.submit_pin("missing", "12345")
    assert (err.value.status, err.value.code) == (404, "CONVERSATION_NOT_FOUND")
    assert len(eng._vault) == 0


async def test_failed_resume_keeps_interrupt(monkeypatch: pytest.MonkeyPatch) -> None:
    mfs = FakeMfsClient()
    eng, _ = engine([], mfs)
    cid = await new_conversation(eng)
    await interrupt_at(
        eng, cid, "await_confirmation", phase="awaiting_confirmation", **PENDING_SEND
    )

    async def down(customer_id: str) -> Any:
        raise MfsUnavailable()

    with monkeypatch.context() as patch:
        patch.setattr(mfs, "get_customer", down)
        with pytest.raises(ChatError) as err:
            await eng.handle_message(cid, "yes")
    assert (err.value.status, err.value.code) == (503, "MFS_UNAVAILABLE")
    snap = await eng._graph.aget_state(cfg(cid))
    assert snap.next == ("await_confirmation",)
    assert snap.values["phase"] == "awaiting_confirmation"
    reply = await eng.handle_message(cid, "yes")  # resumes the same interrupt
    assert [m["text"] for m in reply["messages"]] == [replies.PIN_REQUEST_TEXT]


# PinVault


def test_pin_vault_single_use_and_discard() -> None:
    vault = PinVault()
    ticket = vault.put("12345")
    assert ticket != "12345" and "12345" not in repr(vault)
    assert vault.take(ticket) == "12345"
    with pytest.raises(PinTicketError):
        vault.take(ticket)
    other = vault.put("11111")
    vault.discard(other)
    assert other not in vault and len(vault) == 0
    with pytest.raises(PinTicketError):
        vault.take(other)


# Locking


class SlowLLM(FakeLLMClient):
    def __init__(self, script: list) -> None:
        super().__init__(script)
        self.spans: list[tuple[float, float]] = []

    async def chat(self, **kwargs: Any) -> LLMResponse:
        start = time.perf_counter()
        await asyncio.sleep(0.05)
        result = await super().chat(**kwargs)
        self.spans.append((start, time.perf_counter()))
        return result


def _overlap(a: tuple[float, float], b: tuple[float, float]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


async def test_same_conversation_is_serialised() -> None:
    model = SlowLLM([HELP, HELP])
    eng = ChatEngine(AISettings(llm_provider="anthropic"), FakeMfsClient(), model, LOG)
    cid = await new_conversation(eng)
    await asyncio.gather(eng.handle_message(cid, "a"), eng.handle_message(cid, "b"))
    assert len(model.spans) == 2 and not _overlap(*model.spans)
    history = (await eng._graph.aget_state(cfg(cid))).values["history"]
    assert [h["role"] for h in history] == ["user", "assistant", "user", "assistant"]


async def test_different_conversations_overlap() -> None:
    model = SlowLLM([HELP, HELP])
    eng = ChatEngine(AISettings(llm_provider="anthropic"), FakeMfsClient(), model, LOG)
    a, b = await new_conversation(eng), await new_conversation(eng)
    await asyncio.gather(eng.handle_message(a, "a"), eng.handle_message(b, "b"))
    assert len(model.spans) == 2 and _overlap(*model.spans)


# Registry: LRU eviction and reset


async def test_lru_eviction_drops_checkpoint_thread() -> None:
    eng, _ = engine([HELP])
    ids = [await new_conversation(eng) for _ in range(100)]
    await eng.handle_message(ids[0], "hi")  # ids[0] is now the most recently used
    newest = await new_conversation(eng)  # 101st: evicts ids[1]
    assert len(eng._registry) == 100 and newest in eng._registry
    assert ids[0] in eng._registry and ids[1] not in eng._registry
    assert (await eng._graph.aget_state(cfg(ids[1]))).values == {}
    assert (await eng._graph.aget_state(cfg(ids[0]))).values["history"]
    with pytest.raises(ChatError) as err:
        await eng.handle_message(ids[1], "hi")
    assert err.value.code == "CONVERSATION_NOT_FOUND"


async def test_reset_all_empties_registry_and_checkpointer() -> None:
    eng, _ = engine([HELP])
    cid = await new_conversation(eng)
    await eng.handle_message(cid, "hi")
    await new_conversation(eng)
    eng.reset_all()
    assert len(eng._registry) == 0
    assert [c async for c in eng._saver.alist(None)] == []
    with pytest.raises(ChatError):
        await eng.handle_message(cid, "hi")


# Logs


async def test_logs_have_node_names_not_text(caplog: pytest.LogCaptureFixture) -> None:
    secret = "walrus-9921-quartz"
    eng, _ = engine([HELP])
    with caplog.at_level(logging.DEBUG):
        cid = await new_conversation(eng)
        await interrupt_at(
            eng, cid, "await_confirmation", phase="awaiting_confirmation", **PENDING_SEND
        )
        await eng.handle_message(cid, secret)
        await eng.handle_message(cid, secret)
    assert secret not in caplog.text
    nodes = [r.fields["node"] for r in caplog.records if getattr(r, "fields", {}).get("node")]
    assert "interpret" in nodes and "await_confirmation" in nodes


# Import boundary


def _sources() -> list[Path]:
    return [p for p in ROOT.rglob("*.py") if ".venv" not in p.parts]


def test_only_graph_and_service_import_langgraph() -> None:
    pattern = re.compile(r"^\s*(import|from)\s+langgraph\b", re.MULTILINE)
    allowed = {ROOT / "ai" / "service.py"}
    offenders = [
        p.relative_to(ROOT)
        for p in _sources()
        if pattern.search(p.read_text())
        and p not in allowed
        and (ROOT / "ai" / "graph") not in p.parents
    ]
    assert offenders == []


def test_no_chain_framework_anywhere() -> None:
    word = "lang" + "chain"
    assert [p.relative_to(ROOT) for p in _sources() if word in p.read_text().lower()] == []


# Round-1 retry on a call-less answer (T-20)

NO_CALL = LLMResponse(text="Sure, I can help.", tool_calls=[], finish_reason="stop", usage=None)
SEND_50 = turn(
    ("start_action", {"action": "send_money", "phrasing": "request",
                      "receiver": "Rafiq Ahmed", "amount": 50}),
)  # fmt: skip


async def test_round_one_without_tool_call_is_retried_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    eng, model = engine([NO_CALL, SEND_50])
    cid = await new_conversation(eng)
    with caplog.at_level(logging.INFO):
        reply = await eng.handle_message(cid, "send 50 taka to Rafiq Ahmed")
    summary = next(m["card"] for m in reply["messages"] if m["card"])
    assert summary["type"] == "summary" and summary["amount_poisha"] == 5000
    assert summary["counterparty"]["name"] == "Rafiq Ahmed"
    assert len(model.requests) == 2
    first, second = model.requests
    assert first["tool_choice"] == second["tool_choice"] == "required"
    assert first["messages"] == second["messages"]
    assert first["system"] == second["system"] and first["tools"] == second["tools"]
    retry = [r for r in caplog.records if r.getMessage() == "interpret_retry"]
    assert len(retry) == 1 and retry[0].fields == {"round": 2}
    assert "Rafiq" not in caplog.text


async def test_two_call_less_answers_get_the_unclear_reply() -> None:
    eng, model = engine([NO_CALL, NO_CALL, SEND_50])
    cid = await new_conversation(eng)
    reply = await eng.handle_message(cid, "send 50 taka to Rafiq Ahmed")
    assert [m["text"] for m in reply["messages"]] == [replies.UNCLEAR_TEXT]
    assert reply["messages"][0]["card"]["type"] == "help"
    assert len(model.requests) == 2
    values = (await eng._graph.aget_state(cfg(cid))).values
    assert values["action"] is None and values["phase"] == "idle"


async def test_accepted_round_one_is_not_retried() -> None:
    eng, model = engine([turn(("show_balance", {}))])
    cid = await new_conversation(eng)
    reply = await eng.handle_message(cid, "balance?")
    assert reply["messages"][0]["card"]["type"] == "balance"
    assert len(model.requests) == 1


async def test_provider_error_is_not_retried() -> None:
    timeout = ChatError(503, "AI_PROVIDER_TIMEOUT", "The assistant took too long to answer.")
    eng, model = engine([timeout, SEND_50])
    cid = await new_conversation(eng)
    with pytest.raises(ChatError) as err:
        await eng.handle_message(cid, "send 50 taka to Rafiq Ahmed")
    assert (err.value.status, err.value.code) == (503, "AI_PROVIDER_TIMEOUT")
    assert len(model.requests) == 1
    snap = await eng._graph.aget_state(cfg(cid))
    assert snap.values["phase"] == "idle" and snap.values["history"] == []
