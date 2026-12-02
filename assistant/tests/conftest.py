import os

import pytest

# Values from .env.example; set before main is imported.
os.environ.setdefault("MFS_MCP_URL", "http://127.0.0.1:1/mcp")
os.environ.setdefault("MFS_TIMEOUT_SECONDS", "2")
os.environ.setdefault("LLM_PROVIDER", "anthropic")
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
