"""FakeMfsClient: in-memory MfsClient with a small seed, same rules and error codes as mfs."""

import secrets
import string
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from mcp_client.client import (
    ALLOWED_TOOLS,
    Accounts,
    Action,
    Agent,
    AutoApprove,
    Counterparty,
    Customer,
    CustomerWithPin,
    ExecuteResult,
    FindResult,
    Match,
    MfsError,
    MfsUnavailable,
    Quote,
    Receipt,
    ResetResult,
    Settings,
    Step,
    TransactionItem,
    Transactions,
)

DHAKA = timezone(timedelta(hours=6))
DEMO_PIN = "12345"
START_BALANCE = 50000

# Whole-taka limits per action, in poisha (contracts/api.md, MFS MCP tools).
LIMITS: dict[str, tuple[int, int]] = {
    "send_money": (10_00, 25_000_00),
    "cash_out": (50_00, 25_000_00),
    "mobile_recharge": (20_00, 1_000_00),
}
OPERATORS = {
    "017": "Grameenphone",
    "013": "Grameenphone",
    "019": "Banglalink",
    "014": "Banglalink",
    "018": "Robi/Airtel",
    "016": "Robi/Airtel",
    "015": "Teletalk",
}
ACTIONS = ("send_money", "cash_out", "mobile_recharge")
STEP_LABELS = ("Verifying PIN", "Processing payment", "Payment processed")

SEED_CUSTOMERS = [
    ("c-nadia", "Nadia Akter", "01711234567"),
    ("c-rafiq-ahmed", "Rafiq Ahmed", "01812345678"),
    ("c-rafiq-hasan", "Rafiq Hasan", "01912345670"),
    ("c-tania", "Tania Rahman", "01612345679"),
]
SEED_AGENTS = [("a-mirpur", "Mirpur Telecom", "01755000111")]


def fee_for(action: str, amount_poisha: int) -> int:
    if action != "cash_out":
        return 0
    return (amount_poisha * 185 + 5000) // 10000  # round half up


def operator_for(number: str) -> str | None:
    return OPERATORS.get(number[:3])


def normalize_number(query: str) -> tuple[str, bool]:
    s = query.strip().replace(" ", "").replace("-", "")
    s = s.removeprefix("+88")
    return s, s != "" and s.isdigit()


def valid_number(number: str) -> bool:
    return len(number) == 11 and number.startswith("01") and number.isdigit()


def _name_matches(name: str, query: str) -> bool:
    q = " ".join(query.split()).lower()
    return " ".join(name.split()).lower() == q or any(w.lower() == q for w in name.split())


@dataclass
class _Account:
    id: str
    name: str
    number: str
    type: str
    balance_poisha: int = 0
    pin: str = DEMO_PIN


@dataclass
class _Tx:
    code: str
    kind: str
    sender_id: str
    receiver_id: str | None
    counterparty_number: str
    operator: str | None
    amount_poisha: int
    fee_poisha: int
    auto_approved: bool
    created_at: str


@dataclass
class _State:
    accounts: dict[str, _Account] = field(default_factory=dict)
    txs: list[_Tx] = field(default_factory=list)
    settings: dict[str, dict[str, bool]] = field(default_factory=dict)
    idempotency: dict[str, ExecuteResult] = field(default_factory=dict)


def _err(code: str, message: str, details: list[Any] | None = None) -> MfsError:
    return MfsError(code, message, details or [])


class FakeMfsClient:
    """In-memory MfsClient for tests. `calls` records every tool name called."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.unavailable = False
        self._state = self._seed()

    @staticmethod
    def _seed() -> _State:
        state = _State()
        for cid, name, number in SEED_CUSTOMERS:
            state.accounts[cid] = _Account(cid, name, number, "customer", START_BALANCE)
            state.settings[cid] = {a: False for a in ACTIONS}
        for aid, name, number in SEED_AGENTS:
            state.accounts[aid] = _Account(aid, name, number, "agent", START_BALANCE)
        return state

    def _enter(self, name: str) -> None:
        if name not in ALLOWED_TOOLS:
            raise _err("TOOL_NOT_ALLOWED", f"Tool {name!r} is not allowed.")
        if self.unavailable:
            raise MfsUnavailable("MFS MCP server is unavailable.")
        self.calls.append(name)

    def _customer(self, customer_id: str) -> _Account:
        acc = self._state.accounts.get(customer_id)
        if acc is None or acc.type != "customer":
            raise _err("CUSTOMER_NOT_FOUND", "No customer with that id.")
        return acc

    def _by_number(self, number: str) -> _Account | None:
        return next((a for a in self._state.accounts.values() if a.number == number), None)

    @staticmethod
    def _check_action(action: str) -> None:
        if action not in ACTIONS:
            raise _err("VALIDATION_ERROR", "Unknown action.")

    @staticmethod
    def _check_amount(action: str, amount_poisha: int) -> None:
        if amount_poisha % 100 != 0:
            raise _err("VALIDATION_ERROR", "Amount must be whole taka.")
        lo, hi = LIMITS[action]
        if not lo <= amount_poisha <= hi:
            raise _err(
                "AMOUNT_OUT_OF_RANGE",
                "Amount is out of range.",
                [{"min_poisha": lo, "max_poisha": hi}],
            )

    # -- tools ---------------------------------------------------------------

    async def call(self, name: str, args: dict[str, Any]) -> Any:
        """Generic entry with the same allow-list as HttpMfsClient."""
        self._enter(name)
        self.calls.pop()
        method = getattr(self, name)
        result = await method(**args)
        return result.model_dump()

    async def list_accounts(self) -> Accounts:
        self._enter("list_accounts")
        accs = sorted(self._state.accounts.values(), key=lambda a: a.name)
        return Accounts(
            customers=[
                CustomerWithPin(
                    id=a.id,
                    name=a.name,
                    number=a.number,
                    balance_poisha=a.balance_poisha,
                    demo_pin=a.pin,
                )
                for a in accs
                if a.type == "customer"
            ],
            agents=[
                Agent(id=a.id, name=a.name, number=a.number) for a in accs if a.type == "agent"
            ],
        )

    async def get_customer(self, customer_id: str) -> Customer:
        self._enter("get_customer")
        a = self._customer(customer_id)
        return Customer(id=a.id, name=a.name, number=a.number, balance_poisha=a.balance_poisha)

    async def find_accounts(self, query: str) -> FindResult:
        self._enter("find_accounts")
        if not query.strip() or len(query) > 60:
            raise _err("VALIDATION_ERROR", "Query must be 1 to 60 characters.")
        number, is_number = normalize_number(query)
        accs = sorted(self._state.accounts.values(), key=lambda a: a.name)
        if is_number:
            matches = [a for a in accs if a.number == number]
            ok = valid_number(number)
            kind, op = "number", (operator_for(number) if ok else None)
        else:
            matches = [a for a in accs if _name_matches(a.name, query)]
            kind, ok, op = "name", True, None
        return FindResult(
            kind=kind,
            number_valid=ok,
            operator=op,
            matches=[Match(id=a.id, name=a.name, number=a.number, type=a.type) for a in matches],
        )

    async def get_transactions(self, customer_id: str, limit: int) -> Transactions:
        self._enter("get_transactions")
        me = self._customer(customer_id)
        if not 1 <= limit <= 10:
            raise _err("VALIDATION_ERROR", "limit must be 1 to 10.")
        mine = [t for t in self._state.txs if me.id in (t.sender_id, t.receiver_id)]
        items = []
        for t in list(reversed(mine))[:limit]:
            out = t.sender_id == me.id
            other_id = t.receiver_id if out else t.sender_id
            other = self._state.accounts.get(other_id) if other_id else None
            items.append(
                TransactionItem(
                    transaction_code=t.code,
                    kind=t.kind,
                    direction="out" if out else "in",
                    counterparty_name=other.name if other else None,
                    counterparty_number=t.counterparty_number if out else me_number(other),
                    operator=t.operator,
                    amount_poisha=t.amount_poisha,
                    fee_poisha=t.fee_poisha if out else 0,
                    auto_approved=t.auto_approved,
                    created_at=t.created_at,
                )
            )
        return Transactions(items=items)

    async def get_settings(self, customer_id: str) -> Settings:
        self._enter("get_settings")
        self._customer(customer_id)
        return Settings(auto_approve=AutoApprove(**self._state.settings[customer_id]))

    async def set_auto_approve(self, customer_id: str, action: Action, enabled: bool) -> Settings:
        self._enter("set_auto_approve")
        self._customer(customer_id)
        self._check_action(action)
        self._state.settings[customer_id][action] = bool(enabled)
        return Settings(auto_approve=AutoApprove(**self._state.settings[customer_id]))

    async def quote(self, customer_id: str, action: Action, amount_poisha: int) -> Quote:
        self._enter("quote")
        me = self._customer(customer_id)
        self._check_action(action)
        self._check_amount(action, amount_poisha)
        fee = fee_for(action, amount_poisha)
        total = amount_poisha + fee
        return Quote(
            fee_poisha=fee,
            total_poisha=total,
            balance_poisha=me.balance_poisha,
            balance_after_poisha=me.balance_poisha - total,
            sufficient=total <= me.balance_poisha,
        )

    async def execute_transaction(
        self,
        customer_id: str,
        action: Action,
        amount_poisha: int,
        counterparty_number: str,
        pin: str,
        idempotency_key: str,
        auto_approved: bool,
    ) -> ExecuteResult:
        self._enter("execute_transaction")
        if not idempotency_key:
            raise _err("VALIDATION_ERROR", "idempotency_key is required.")
        if idempotency_key in self._state.idempotency:
            return self._state.idempotency[idempotency_key]
        me = self._customer(customer_id)
        self._check_action(action)

        def fail(step: int, code: str, message: str, extra: list[Any] | None = None) -> MfsError:
            steps = [
                {"label": STEP_LABELS[i], "status": "done" if i < step else "failed"}
                for i in range(step + 1)
            ]
            return _err(code, message, [{"steps": steps}, *(extra or [])])

        if pin != me.pin:
            raise fail(0, "PIN_INCORRECT", "The PIN is incorrect.")
        try:
            self._check_amount(action, amount_poisha)
        except MfsError as exc:
            raise fail(1, exc.code, exc.message, exc.details) from None
        receiver: _Account | None = None
        number = normalize_number(counterparty_number)[0]
        op: str | None = None
        if action == "send_money":
            receiver = self._by_number(number)
            if receiver is None or receiver.type != "customer":
                raise fail(1, "RECEIVER_NOT_FOUND", "No bKash account with that number.")
            if receiver.id == me.id:
                raise fail(1, "SELF_TRANSFER", "You cannot send money to yourself.")
        elif action == "cash_out":
            receiver = self._by_number(number)
            if receiver is None:
                raise fail(1, "AGENT_NOT_FOUND", "No agent with that number.")
            if receiver.type != "agent":
                raise fail(1, "NOT_AN_AGENT", "That number is not an agent.")
        else:
            op = operator_for(number) if valid_number(number) else None
            if op is None:
                raise fail(1, "INVALID_PHONE", "That phone number is not valid.")
        fee = fee_for(action, amount_poisha)
        if amount_poisha + fee > me.balance_poisha:
            raise fail(1, "INSUFFICIENT_BALANCE", "Not enough balance.")

        me.balance_poisha -= amount_poisha + fee
        if receiver is not None:
            receiver.balance_poisha += amount_poisha
        code = "TX" + "".join(
            secrets.choice(string.ascii_uppercase + string.digits) for _ in range(8)
        )
        created = datetime.now(DHAKA).isoformat(timespec="seconds")
        self._state.txs.append(
            _Tx(
                code,
                action,
                me.id,
                receiver.id if receiver else None,
                number,
                op,
                amount_poisha,
                fee,
                bool(auto_approved),
                created,
            )
        )
        result = ExecuteResult(
            steps=[Step(label=label, status="done") for label in STEP_LABELS],
            receipt=Receipt(
                transaction_code=code,
                action=action,
                counterparty=Counterparty(
                    name=receiver.name if receiver else None, number=number, operator=op
                ),
                amount_poisha=amount_poisha,
                fee_poisha=fee,
                balance_after_poisha=me.balance_poisha,
                created_at=created,
                auto_approved=bool(auto_approved),
            ),
        )
        self._state.idempotency[idempotency_key] = result
        return result

    async def reset_demo(self) -> ResetResult:
        self._enter("reset_demo")
        self._state = self._seed()
        return ResetResult(status="reset")


def me_number(account: _Account | None) -> str:
    return account.number if account else ""
