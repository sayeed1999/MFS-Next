"""Contract error format and exception handlers.

Every error body: {"error": {"code": "STRING_CODE", "message": "human text", "details": []}}
"""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from mcp_client import MfsUnavailable
from starlette.exceptions import HTTPException as StarletteHTTPException

from logger import get_logger

log = get_logger("assistant.errors")


class ApiError(Exception):
    def __init__(
        self, status: int, code: str, message: str, details: list[Any] | None = None
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details if details is not None else []


def error_response(
    status: int, code: str, message: str, details: list[Any] | None = None
) -> JSONResponse:
    body = {"error": {"code": code, "message": message, "details": details or []}}
    return JSONResponse(status_code=status, content=body)


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


async def _api_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ApiError)
    if exc.status >= 500:
        fields = {"request_id": _request_id(request), "code": exc.code, "path": request.url.path}
        log.error(exc.message, extra={"fields": fields})
    return error_response(exc.status, exc.code, exc.message, exc.details)


async def _validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    details = [
        {"field": ".".join(str(p) for p in e.get("loc", ())), "message": e.get("msg", "")}
        for e in exc.errors()
    ]
    return error_response(400, "VALIDATION_ERROR", "The request is not valid.", details)


async def _http_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    if exc.status_code == 404:
        return error_response(404, "NOT_FOUND", "Not found.")
    if exc.status_code == 405:
        return error_response(404, "NOT_FOUND", "Not found.")
    if exc.status_code < 500:
        return error_response(400, "VALIDATION_ERROR", str(exc.detail))
    return error_response(500, "INTERNAL_ERROR", "Something went wrong.")


async def _mfs_unavailable(request: Request, exc: Exception) -> JSONResponse:
    log.error(
        "mfs unavailable",
        extra={"fields": {"request_id": _request_id(request), "path": request.url.path}},
    )
    return error_response(503, "MFS_UNAVAILABLE", "The MFS service is not answering.")


def unhandled_response(request: Request, exc: Exception) -> JSONResponse:
    """500 INTERNAL_ERROR with no traceback in the body; the error is logged with context."""
    fields = {
        "request_id": _request_id(request),
        "path": request.url.path,
        "exc_type": type(exc).__name__,
    }
    log.error("unhandled error", extra={"fields": fields})
    return error_response(500, "INTERNAL_ERROR", "Something went wrong.")


async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
    return unhandled_response(request, exc)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(MfsUnavailable, _mfs_unavailable)
    app.add_exception_handler(Exception, _unhandled)
