"""MfsClient interface, data shapes and errors (contracts/api.md, MFS MCP tools)."""

from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

Action = Literal["send_money", "cash_out", "mobile_recharge"]

ALLOWED_TOOLS: frozenset[str] = frozenset(
    {
        "list_accounts",
        "get_customer",
        "find_accounts",
        "get_transactions",
        "get_settings",
        "set_auto_approve",
        "quote",
        "execute_transaction",
        "reset_demo",
    }
)


class MfsError(Exception):
    """A tool failure with a contract error code."""

    def __init__(self, code: str, message: str = "", details: list[Any] | None = None) -> None:
        super().__init__(f"{code}: {message}" if message else code)
        self.code = code
        self.message = message or code
        self.details = details if details is not None else []


class MfsUnavailable(Exception):
    """The MFS MCP server did not answer (connection failure or timeout)."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class CustomerWithPin(_Model):
    id: str
    name: str
    number: str
    balance_poisha: int
    demo_pin: str


class Agent(_Model):
    id: str
    name: str
    number: str


class Accounts(_Model):
    customers: list[CustomerWithPin]
    agents: list[Agent]


class Customer(_Model):
    id: str
    name: str
    number: str
    balance_poisha: int


class Match(_Model):
    id: str
    name: str
    number: str
    type: Literal["customer", "agent"]


class FindResult(_Model):
    kind: Literal["name", "number"]
    number_valid: bool
    operator: str | None
    matches: list[Match]


class TransactionItem(_Model):
    transaction_code: str
    kind: Action
    direction: Literal["in", "out"]
    counterparty_name: str | None
    counterparty_number: str
    operator: str | None
    amount_poisha: int
    fee_poisha: int
    auto_approved: bool
    created_at: str


class Transactions(_Model):
    items: list[TransactionItem]


class AutoApprove(_Model):
    send_money: bool = False
    cash_out: bool = False
    mobile_recharge: bool = False


class Settings(_Model):
    auto_approve: AutoApprove


class Quote(_Model):
    fee_poisha: int
    total_poisha: int
    balance_poisha: int
    balance_after_poisha: int
    sufficient: bool


class Step(_Model):
    label: str
    status: Literal["done", "failed"]


class Counterparty(_Model):
    name: str | None
    number: str
    operator: str | None


class Receipt(_Model):
    transaction_code: str
    action: Action
    counterparty: Counterparty
    amount_poisha: int
    fee_poisha: int
    balance_after_poisha: int
    created_at: str
    auto_approved: bool


class ExecuteResult(_Model):
    steps: list[Step]
    receipt: Receipt


class ResetResult(_Model):
    status: str = Field(default="reset")


class MfsClient(Protocol):
    """One async method per MFS MCP tool. Raises MfsError or MfsUnavailable."""

    async def list_accounts(self) -> Accounts: ...

    async def get_customer(self, customer_id: str) -> Customer: ...

    async def find_accounts(self, query: str) -> FindResult: ...

    async def get_transactions(self, customer_id: str, limit: int) -> Transactions: ...

    async def get_settings(self, customer_id: str) -> Settings: ...

    async def set_auto_approve(
        self, customer_id: str, action: Action, enabled: bool
    ) -> Settings: ...

    async def quote(self, customer_id: str, action: Action, amount_poisha: int) -> Quote: ...

    async def execute_transaction(
        self,
        customer_id: str,
        action: Action,
        amount_poisha: int,
        counterparty_number: str,
        pin: str,
        idempotency_key: str,
        auto_approved: bool,
    ) -> ExecuteResult: ...

    async def reset_demo(self) -> ResetResult: ...
