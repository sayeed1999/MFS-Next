"""Shapes of the customer, settings and demo endpoints (contracts/api.md, Customers)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, StrictBool

Action = Literal["send_money", "cash_out", "mobile_recharge"]


class Customer(BaseModel):
    customer_id: str
    name: str
    number: str
    balance_poisha: int


class CustomerWithPin(Customer):
    demo_pin: str


class Agent(BaseModel):
    agent_id: str
    name: str
    number: str


class CustomerList(BaseModel):
    customers: list[CustomerWithPin]
    agents: list[Agent]


class AutoApprove(BaseModel):
    send_money: bool
    cash_out: bool
    mobile_recharge: bool


class Settings(BaseModel):
    auto_approve: AutoApprove


class AutoApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: StrictBool
    consent: StrictBool | None = None


class ResetResponse(BaseModel):
    status: Literal["reset"]
