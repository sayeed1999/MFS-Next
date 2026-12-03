"""Slot order and validators for the action flows (contracts/ai.md, Flow rules). Validators call
MFS `find_accounts` and `quote` only; they never write state. MfsUnavailable propagates so the
calling node writes nothing. `slots` holds only valid values (JSON types):
  receiver | agent | phone_number: what the customer sees (name, or number)
  use_own_number, amount_taka, account_id, name, number, operator."""

from dataclasses import dataclass, field
from typing import Any, Literal

from mcp_client import MfsClient, MfsError
from mcp_client.client import FindResult

from ai import replies

COUNTERPARTY = {"send_money": "receiver", "cash_out": "agent", "mobile_recharge": "phone_number"}
SLOT_ORDER = {action: (slot, "amount") for action, slot in COUNTERPARTY.items()}
RESOLVED_KEYS = ("account_id", "name", "number", "operator", "use_own_number")
DETAIL_KEYS = ("receiver", "agent", "phone_number", "use_own_number", "amount")
DEFAULT_LIMITS = {
    "send_money": (10_00, 25_000_00),
    "cash_out": (50_00, 25_000_00),
    "mobile_recharge": (20_00, 1_000_00),
}

Status = Literal["valid", "invalid", "choose"]


@dataclass
class Check:
    status: Status
    values: dict[str, Any] = field(default_factory=dict)  # merged into slots when valid
    parts: list[dict[str, Any]] = field(default_factory=list)  # error reply parts
    choices: list[dict[str, Any]] = field(default_factory=list)
    quote: dict[str, Any] | None = None


def slot_filled(slots: dict[str, Any], slot: str) -> bool:
    key = "amount_taka" if slot == "amount" else slot
    return slots.get(key) is not None


def missing_slots(action: str, slots: dict[str, Any]) -> list[str]:
    return [s for s in SLOT_ORDER[action] if not slot_filled(slots, s)]


def normalize_number(text: str) -> str:
    return text.strip().replace(" ", "").replace("-", "").removeprefix("+88")


def _invalid(text: str, card: dict[str, Any] | None = None) -> Check:
    return Check("invalid", parts=[replies.message(text, card)])


async def _find(mfs: MfsClient, query: str) -> FindResult | None:
    try:
        return await mfs.find_accounts(query)
    except MfsError as exc:
        if exc.code == "VALIDATION_ERROR":
            return None
        raise


def _choice(match: Any) -> dict[str, Any]:
    return {"customer_id": match.id, "name": match.name, "number": match.number}


def resolved(slot: str, display: str, match_id: str | None, name: str | None, number: str,
              operator: str | None) -> dict[str, Any]:  # fmt: skip
    return {slot: display, "account_id": match_id, "name": name, "number": number,
            "operator": operator}  # fmt: skip


async def check_receiver(mfs: MfsClient, raw: str, own_number: str) -> Check:
    """R-04, R-06: valid number, one customer (not self), several -> choose."""
    res = await _find(mfs, raw)
    if res is not None and res.kind == "number" and not res.number_valid:
        return _invalid(replies.INVALID_NUMBER_TEXT)
    customers = [m for m in (res.matches if res else []) if m.type == "customer"]
    others = [m for m in customers if m.number != own_number]
    if customers and not others:
        return _invalid(replies.SELF_SEND_TEXT)
    if not others:
        return _invalid(replies.NO_ACCOUNT_TEXT, replies.no_account_card(raw))
    if len(others) > 1:
        return Check("choose", choices=[_choice(m) for m in others])
    m = others[0]
    return Check("valid", resolved("receiver", m.name, m.id, m.name, m.number, None))


async def check_agent(mfs: MfsClient, raw: str) -> Check:
    """R-07: an agent by number or name; a customer number is refused."""
    res = await _find(mfs, raw)
    matches = res.matches if res else []
    agents = [m for m in matches if m.type == "agent"]
    if len(agents) == 1:
        m = agents[0]
        return Check("valid", resolved("agent", m.name, m.id, m.name, m.number, None))
    if len(agents) > 1:
        return Check("choose", choices=[_choice(m) for m in agents])
    if any(m.type == "customer" for m in matches):
        return _invalid(replies.NOT_AN_AGENT_TEXT)
    return _invalid(replies.AGENT_NOT_FOUND_TEXT)


async def check_phone(mfs: MfsClient, raw: str | None, own_number: str) -> Check:
    """R-08: `raw` None means use_own_number (never asked). The operator comes from MFS."""
    number = own_number if raw is None else normalize_number(raw)
    res = await _find(mfs, number or (raw or ""))
    if res is None or res.kind != "number" or not res.number_valid or res.operator is None:
        return _invalid(replies.PHONE_INVALID_TEXT)
    values = resolved("phone_number", number, None, None, number, res.operator)
    values["use_own_number"] = raw is None
    return Check("valid", values)


async def check_amount(mfs: MfsClient, customer_id: str, action: str, amount: float) -> Check:
    """R-04: whole taka, inside the action limits, enough balance (with the fee)."""
    if amount != int(amount):
        return _invalid(replies.WHOLE_TAKA_TEXT)
    taka = int(amount)
    try:
        quote = await mfs.quote(customer_id, action, taka * 100)  # type: ignore[arg-type]
    except MfsError as exc:
        if exc.code == "AMOUNT_OUT_OF_RANGE":
            lo, hi = DEFAULT_LIMITS[action]
            detail = exc.details[0] if exc.details and isinstance(exc.details[0], dict) else {}
            lo, hi = int(detail.get("min_poisha", lo)), int(detail.get("max_poisha", hi))
            return _invalid(replies.amount_range_text(action, lo, hi))
        if exc.code == "VALIDATION_ERROR":
            return _invalid(replies.WHOLE_TAKA_TEXT)
        raise
    if not quote.sufficient:
        return _invalid(replies.low_balance_text(quote.balance_poisha))
    return Check("valid", {"amount_taka": taka}, quote=quote.model_dump())


def pick_choice(text: str, choices: list[dict[str, Any]]) -> dict[str, Any] | None:
    """awaiting_choice: a listed match by its number or exact full name."""
    t = text.strip()
    for c in choices:
        if t == c["number"] or t.lower() == str(c["name"]).lower():
            return c
    return None


async def agent_names(mfs: MfsClient) -> list[str]:
    accounts = await mfs.list_accounts()
    return [a.name for a in accounts.agents][:3]
