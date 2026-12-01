"""HttpMfsClient: calls the MFS MCP tools over streamable HTTP, one session per call."""

import logging
import time
from collections.abc import Callable
from typing import Any, TypeVar

import anyio
import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import MCPError
from pydantic import BaseModel, ValidationError

from mcp_client.client import (
    ALLOWED_TOOLS,
    Accounts,
    Action,
    Customer,
    ExecuteResult,
    FindResult,
    MfsError,
    MfsUnavailable,
    Quote,
    ResetResult,
    Settings,
    Transactions,
)
from mcp_client.config import MfsClientConfig

__all__ = ["ALLOWED_TOOLS", "HttpMfsClient"]

M = TypeVar("M", bound=BaseModel)

# JSON-RPC "invalid params": the server rejected the arguments against the tool schema.
_INVALID_PARAMS = -32602
_SECRET_ARGS = frozenset({"pin"})


class _ConnectionFailed(Exception):
    """Internal: the call never got an answer because the connection failed."""


def _is_connection_error(exc: BaseException) -> bool:
    if isinstance(exc, (httpx2.TransportError, OSError)):
        return True
    if isinstance(exc, MCPError):
        return exc.code > -32000 or exc.code < -32700  # transport-level codes, not JSON-RPC errors
    if isinstance(exc, BaseExceptionGroup):
        return any(_is_connection_error(e) for e in exc.exceptions)
    return False


def _find_mcp_error(exc: BaseException) -> MCPError | None:
    if isinstance(exc, MCPError):
        return exc
    if isinstance(exc, BaseExceptionGroup):
        for inner in exc.exceptions:
            found = _find_mcp_error(inner)
            if found is not None:
                return found
    return None


class HttpMfsClient:
    """MfsClient over MCP streamable HTTP. Sends X-Request-ID. Never logs the PIN."""

    def __init__(
        self,
        config: MfsClientConfig,
        logger: logging.Logger,
        request_id_provider: Callable[[], str | None] = lambda: None,
    ) -> None:
        self._config = config
        self._log = logger
        self._request_id = request_id_provider

    # -- tools ---------------------------------------------------------------

    async def list_accounts(self) -> Accounts:
        return await self._call_model("list_accounts", {}, Accounts)

    async def get_customer(self, customer_id: str) -> Customer:
        return await self._call_model("get_customer", {"customer_id": customer_id}, Customer)

    async def find_accounts(self, query: str) -> FindResult:
        return await self._call_model("find_accounts", {"query": query}, FindResult)

    async def get_transactions(self, customer_id: str, limit: int) -> Transactions:
        args = {"customer_id": customer_id, "limit": limit}
        return await self._call_model("get_transactions", args, Transactions)

    async def get_settings(self, customer_id: str) -> Settings:
        return await self._call_model("get_settings", {"customer_id": customer_id}, Settings)

    async def set_auto_approve(self, customer_id: str, action: Action, enabled: bool) -> Settings:
        args = {"customer_id": customer_id, "action": action, "enabled": enabled}
        return await self._call_model("set_auto_approve", args, Settings)

    async def quote(self, customer_id: str, action: Action, amount_poisha: int) -> Quote:
        args = {"customer_id": customer_id, "action": action, "amount_poisha": amount_poisha}
        return await self._call_model("quote", args, Quote)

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
        args = {
            "customer_id": customer_id,
            "action": action,
            "amount_poisha": amount_poisha,
            "counterparty_number": counterparty_number,
            "pin": pin,
            "idempotency_key": idempotency_key,
            "auto_approved": auto_approved,
        }
        return await self._call_model("execute_transaction", args, ExecuteResult)

    async def reset_demo(self) -> ResetResult:
        return await self._call_model("reset_demo", {}, ResetResult)

    # -- transport -----------------------------------------------------------

    async def _call_model(self, name: str, args: dict[str, Any], model: type[M]) -> M:
        data = await self.call(name, args)
        try:
            return model.model_validate(data)
        except ValidationError as exc:
            self._log.error(
                "mfs tool returned an unexpected shape", extra={"fields": {"tool": name}}
            )
            raise MfsError("INTERNAL_ERROR", "MFS returned an unexpected shape.") from exc

    async def call(self, name: str, args: dict[str, Any]) -> Any:
        """Call one allow-listed tool and return its `data`. One retry on connection errors."""
        if name not in ALLOWED_TOOLS:
            self._log.warning("mcp tool refused", extra={"fields": {"tool": name}})
            raise MfsError("TOOL_NOT_ALLOWED", f"Tool {name!r} is not allowed.")
        safe_args = sorted(k for k in args if k not in _SECRET_ARGS)
        for attempt in (1, 2):
            started = time.perf_counter()
            try:
                result = await self._call_once(name, args)
            except _ConnectionFailed as exc:
                fields = {"tool": name, "attempt": attempt, "error": type(exc.__cause__).__name__}
                if attempt == 1:
                    self._log.warning("mfs connection failed, retrying", extra={"fields": fields})
                    continue
                self._log.error("mfs unavailable", extra={"fields": fields})
                raise MfsUnavailable("MFS MCP server is unavailable.") from exc
            except TimeoutError as exc:
                fields = {"tool": name, "timeout_seconds": self._config.timeout_seconds}
                self._log.error("mfs call timed out", extra={"fields": fields})
                raise MfsUnavailable("MFS MCP server did not answer in time.") from exc
            duration_ms = round((time.perf_counter() - started) * 1000, 1)
            self._log.info(
                "mfs tool called",
                extra={"fields": {"tool": name, "args": safe_args, "duration_ms": duration_ms}},
            )
            return result
        raise MfsUnavailable("MFS MCP server is unavailable.")  # pragma: no cover

    async def _call_once(self, name: str, args: dict[str, Any]) -> Any:
        timeout = self._config.timeout_seconds
        headers: dict[str, str] = {}
        request_id = self._request_id()
        if request_id:
            headers["X-Request-ID"] = request_id
        http = httpx2.AsyncClient(headers=headers, timeout=httpx2.Timeout(timeout))
        try:
            with anyio.fail_after(timeout):
                async with Client(
                    streamable_http_client(self._config.url, http_client=http),
                    mode="legacy",
                    read_timeout_seconds=timeout,
                    cache=None,
                ) as client:
                    result = await client.call_tool(name, args)
        except TimeoutError:
            raise
        except MfsError:
            raise
        except BaseException as exc:
            if isinstance(exc, (KeyboardInterrupt, SystemExit, anyio.get_cancelled_exc_class())):
                raise
            mcp_error = _find_mcp_error(exc)
            if mcp_error is not None and not _is_connection_error(mcp_error):
                code = "VALIDATION_ERROR" if mcp_error.code == _INVALID_PARAMS else "INTERNAL_ERROR"
                raise MfsError(code, mcp_error.message) from exc
            if _is_connection_error(exc) or mcp_error is not None:
                raise _ConnectionFailed() from exc
            raise
        finally:
            await http.aclose()
        return self._unwrap(name, result.structured_content, result.is_error)

    def _unwrap(self, name: str, envelope: Any, is_error: bool) -> Any:
        if not isinstance(envelope, dict) or "ok" not in envelope:
            raise MfsError("INTERNAL_ERROR", f"MFS tool {name} returned no envelope.")
        if envelope.get("ok") and not is_error:
            return envelope.get("data")
        err = envelope.get("error") or {}
        raise MfsError(
            str(err.get("code") or "INTERNAL_ERROR"),
            str(err.get("message") or ""),
            list(err.get("details") or []),
        )
