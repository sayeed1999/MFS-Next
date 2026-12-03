"""GET /v1/customers, GET /v1/customers/{id}, settings, auto-approve, POST /v1/demo/reset
(contracts/api.md, Customers)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from mcp_client import MfsClient

from ai.service import ChatEngine
from customers import service
from customers.schemas import (
    Action,
    AutoApproveRequest,
    Customer,
    CustomerList,
    ResetResponse,
    Settings,
)
from deps import get_chat, get_mfs

router = APIRouter(prefix="/v1", tags=["customers"])
Mfs = Annotated[MfsClient, Depends(get_mfs)]
Engine = Annotated[ChatEngine, Depends(get_chat)]


@router.get("/customers", response_model=CustomerList)
async def list_customers(mfs: Mfs) -> CustomerList:
    return await service.list_customers(mfs)


@router.get("/customers/{customer_id}", response_model=Customer)
async def get_customer(customer_id: str, mfs: Mfs) -> Customer:
    return await service.get_customer(mfs, customer_id)


@router.get("/customers/{customer_id}/settings", response_model=Settings)
async def get_settings(customer_id: str, mfs: Mfs) -> Settings:
    return await service.get_settings(mfs, customer_id)


@router.put("/customers/{customer_id}/settings/auto-approve/{action}", response_model=Settings)
async def set_auto_approve(
    customer_id: str, action: Action, body: AutoApproveRequest, mfs: Mfs
) -> Settings:
    return await service.set_auto_approve(mfs, customer_id, action, body.enabled, body.consent)


@router.post("/demo/reset", response_model=ResetResponse)
async def reset_demo(mfs: Mfs, engine: Engine) -> ResetResponse:
    return await service.reset_demo(mfs, engine)
