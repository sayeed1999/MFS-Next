"""Customers, auto-approve settings and demo reset. Calls MfsClient only (plus
ChatEngine.reset_all after a reset, contracts/ai.md)."""

from typing import Protocol

from mcp_client import MfsClient, MfsError, MfsUnavailable
from mcp_client.client import Settings as MfsSettings

from customers.schemas import (
    Action,
    Agent,
    AutoApprove,
    Customer,
    CustomerList,
    CustomerWithPin,
    ResetResponse,
    Settings,
)
from errors import ApiError
from logger import get_logger

log = get_logger("assistant.customers")


class Resettable(Protocol):
    def reset_all(self) -> None: ...


def _api_error(exc: MfsError) -> ApiError:
    if exc.code == "CUSTOMER_NOT_FOUND":
        return ApiError(404, "CUSTOMER_NOT_FOUND", "No customer with that id.")
    if exc.code == "VALIDATION_ERROR":
        return ApiError(400, "VALIDATION_ERROR", exc.message)
    log.error("unexpected mfs error", extra={"fields": {"code": exc.code}})
    return ApiError(500, "INTERNAL_ERROR", "Something went wrong.")


def _unavailable() -> ApiError:
    return ApiError(503, "MFS_UNAVAILABLE", "The MFS service is not answering.")


def _settings(raw: MfsSettings) -> Settings:
    auto = raw.auto_approve
    return Settings(
        auto_approve=AutoApprove(
            send_money=auto.send_money,
            cash_out=auto.cash_out,
            mobile_recharge=auto.mobile_recharge,
        )
    )


async def list_customers(mfs: MfsClient) -> CustomerList:
    try:
        accounts = await mfs.list_accounts()
    except MfsError as exc:
        raise _api_error(exc) from None
    except MfsUnavailable:
        raise _unavailable() from None
    customers = [
        CustomerWithPin(
            customer_id=c.id,
            name=c.name,
            number=c.number,
            balance_poisha=c.balance_poisha,
            demo_pin=c.demo_pin,
        )
        for c in accounts.customers
    ]
    agents = [Agent(agent_id=a.id, name=a.name, number=a.number) for a in accounts.agents]
    return CustomerList(
        customers=sorted(customers, key=lambda c: c.name),
        agents=sorted(agents, key=lambda a: a.name),
    )


async def get_customer(mfs: MfsClient, customer_id: str) -> Customer:
    try:
        c = await mfs.get_customer(customer_id)
    except MfsError as exc:
        raise _api_error(exc) from None
    except MfsUnavailable:
        raise _unavailable() from None
    return Customer(customer_id=c.id, name=c.name, number=c.number, balance_poisha=c.balance_poisha)


async def get_settings(mfs: MfsClient, customer_id: str) -> Settings:
    try:
        return _settings(await mfs.get_settings(customer_id))
    except MfsError as exc:
        raise _api_error(exc) from None
    except MfsUnavailable:
        raise _unavailable() from None


async def set_auto_approve(
    mfs: MfsClient, customer_id: str, action: Action, enabled: bool, consent: bool | None
) -> Settings:
    if enabled and consent is not True:
        raise ApiError(
            400, "CONSENT_REQUIRED", "Turning auto-approve on needs the customer's consent."
        )
    try:
        return _settings(await mfs.set_auto_approve(customer_id, action, enabled))
    except MfsError as exc:
        raise _api_error(exc) from None
    except MfsUnavailable:
        raise _unavailable() from None


async def reset_demo(mfs: MfsClient, engine: Resettable) -> ResetResponse:
    try:
        await mfs.reset_demo()
    except MfsError as exc:
        raise _api_error(exc) from None
    except MfsUnavailable:
        raise _unavailable() from None
    engine.reset_all()  # every open conversation and its checkpoint thread are dropped
    log.info("demo reset")
    return ResetResponse(status="reset")
