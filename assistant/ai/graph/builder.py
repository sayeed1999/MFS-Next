"""build_graph: the compiled assistant_chat graph (contracts/ai.md, Workflow: assistant_chat).
Node names and edges match the contract. `execute` has no inbound edge except from
`await_pin` and no retry policy."""

from collections.abc import Awaitable, Callable
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from ai.graph import nodes_action, nodes_input, nodes_pay, nodes_read, routing
from ai.graph.deps import GraphDeps
from ai.graph.state import ConvState

Node = Callable[[ConvState, GraphDeps], Awaitable[Any]]

NODE_NAMES = (
    "ingest", "pre_route", "interpret", "dispatch", "read_only", "help", "clarify",
    "start_or_switch", "fill_slots", "apply_yes_no", "cancel", "decide_confirm",
    "await_confirmation", "prepare_pin", "await_pin", "execute", "finish", "next_queued",
    "reply",
)  # fmt: skip

_NODES: dict[str, Node] = {
    "ingest": nodes_input.ingest,
    "pre_route": nodes_input.pre_route,
    "interpret": nodes_input.interpret,
    "dispatch": nodes_input.dispatch,
    "read_only": nodes_read.read_only,
    "help": nodes_read.help_node,
    "clarify": nodes_read.clarify,
    "start_or_switch": nodes_action.start_or_switch,
    "fill_slots": nodes_action.fill_slots,
    "apply_yes_no": nodes_action.apply_yes_no,
    "cancel": nodes_action.cancel,
    "decide_confirm": nodes_action.decide_confirm,
    "await_confirmation": nodes_pay.await_confirmation,
    "prepare_pin": nodes_pay.prepare_pin,
    "await_pin": nodes_pay.await_pin,
    "execute": nodes_pay.execute,
    "finish": nodes_pay.finish,
    "next_queued": nodes_action.next_queued,
    "reply": nodes_read.reply,
}

# Nodes that pick their next hop with Command(goto=...) after resuming an interrupt.
_COMMAND_DESTINATIONS: dict[str, tuple[str, ...]] = {
    "await_confirmation": tuple(routing.AWAIT_CONFIRMATION_PATHS),
    "await_pin": tuple(routing.AWAIT_PIN_PATHS),
}


def _bind(name: str, fn: Node, deps: GraphDeps) -> Callable[[ConvState], Awaitable[Any]]:
    async def node(state: ConvState) -> Any:
        # Node name only: never state contents, prompts or text.
        deps.logger.debug("node", extra={"fields": {"node": name}})
        return await fn(state, deps)

    node.__name__ = name
    return node


def build_graph(deps: GraphDeps, checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    graph = StateGraph(ConvState)
    for name in NODE_NAMES:
        graph.add_node(
            name,
            _bind(name, _NODES[name], deps),
            destinations=_COMMAND_DESTINATIONS.get(name),
            retry_policy=None,  # no node is retried; `execute` must never run twice
        )

    graph.add_edge(START, "ingest")
    graph.add_edge("ingest", "pre_route")
    graph.add_conditional_edges("pre_route", routing.route_pre_route, routing.PRE_ROUTE_PATHS)
    graph.add_edge("interpret", "dispatch")
    graph.add_conditional_edges("dispatch", routing.route_dispatch, routing.DISPATCH_PATHS)
    for handler in ("read_only", "help", "clarify"):
        graph.add_conditional_edges(
            handler, routing.route_after_handler, routing.AFTER_HANDLER_PATHS
        )
    graph.add_conditional_edges(
        "start_or_switch", routing.route_start_or_switch, routing.START_OR_SWITCH_PATHS
    )
    graph.add_conditional_edges(
        "apply_yes_no", routing.route_apply_yes_no, routing.APPLY_YES_NO_PATHS
    )
    graph.add_conditional_edges("fill_slots", routing.route_fill_slots, routing.FILL_SLOTS_PATHS)
    graph.add_conditional_edges(
        "decide_confirm", routing.route_decide_confirm, routing.DECIDE_CONFIRM_PATHS
    )
    graph.add_edge("prepare_pin", "await_pin")
    graph.add_edge("execute", "finish")
    graph.add_conditional_edges("finish", routing.route_finish, routing.FINISH_PATHS)
    graph.add_edge("cancel", "next_queued")
    graph.add_conditional_edges("next_queued", routing.route_next_queued, routing.NEXT_QUEUED_PATHS)
    graph.add_edge("reply", END)
    return graph.compile(checkpointer=checkpointer, name="assistant_chat")
