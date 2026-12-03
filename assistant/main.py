"""assistant app: wiring, middleware, health and the feature routers."""

import sys
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from mcp_client import MfsClient, MfsClientConfig
from mcp_client.http import HttpMfsClient
from pydantic import ValidationError

from ai.graph.checkpoint import make_checkpointer
from ai.llm import get_ai_client
from ai.service import ChatEngine
from config import Settings, get_settings
from conversations.router import router as conversations_router
from customers.router import router as customers_router
from errors import install_error_handlers, unhandled_response
from logger import get_logger, setup_logging

_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)


def current_request_id() -> str | None:
    return _request_id.get()


def _load_settings() -> Settings:
    try:
        return get_settings()
    except ValidationError as exc:
        # Name and rule only, never the value (it may be a key).
        problems = sorted(
            {f"{str(e['loc'][0]).upper()} ({e['msg']})" for e in exc.errors() if e.get("loc")}
        )
        print(f"config error: missing or invalid env: {', '.join(problems)}", file=sys.stderr)
        raise SystemExit(1) from None


settings = _load_settings()
setup_logging(settings.app.log_level)
get_logger("httpx2").setLevel("WARNING")  # the MCP transport logs every POST at info
get_logger("uvicorn.access").disabled = True  # our middleware writes the one JSON request line
log = get_logger("assistant.request")


def build_mfs_client() -> MfsClient:
    config = MfsClientConfig(
        url=settings.mfs.mfs_mcp_url, timeout_seconds=settings.mfs.mfs_timeout_seconds
    )
    return HttpMfsClient(config, get_logger("assistant.mfs"), current_request_id)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Built once at startup: the checkpointer (in-memory, contracts/ai.md) and the chat engine.
    ai_log = get_logger("assistant.ai")
    app.state.chat = ChatEngine(
        settings.ai,
        app.state.mfs,
        get_ai_client(settings.ai, ai_log),
        ai_log,
        checkpointer=make_checkpointer(settings.ai),
    )
    yield


app = FastAPI(title="MFS Next assistant", version="0.1.0", lifespan=lifespan)
app.state.mfs = build_mfs_client()
install_error_handlers(app)


@app.middleware("http")
async def request_context(request: Request, call_next) -> Response:
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    token = _request_id.set(request_id)
    started = time.perf_counter()
    try:
        try:
            response = await call_next(request)
        except Exception as exc:  # noqa: BLE001 - last resort, contract 500 body
            response = unhandled_response(request, exc)
        response.headers["X-Request-ID"] = request_id
        duration_ms = round((time.perf_counter() - started) * 1000, 1)
        fields = {
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": duration_ms,
        }
        level = log.error if response.status_code >= 500 else log.info
        level("request", extra={"fields": fields})
        return response
    finally:
        _request_id.reset(token)


# CORS is added last so it wraps everything, including error responses.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.app.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(customers_router)
app.include_router(conversations_router)
