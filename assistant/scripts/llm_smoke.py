"""Opt-in live smoke test of the selected LLM provider (not part of `uv run pytest`).

One tool-calling request through get_ai_client and the real adapter. Needs network and the
selected provider's key in the environment, e.g. from the root .env:
    LLM_PROVIDER=openrouter uv run --env-file ../.env python -m scripts.llm_smoke
Ollama needs no key: LLM_PROVIDER=ollama OLLAMA_BASE_URL=http://localhost:11434/v1 ...
Prints provider, model, tool calls, finish reason and token counts only (never the key)."""

import asyncio
import logging
import sys

from ai.errors import ChatError
from ai.llm import Message, get_ai_client
from ai.tools import tool_definitions
from config import AISettings
from logger import get_logger, setup_logging

SYSTEM = "You interpret requests for a demo mobile money app. Always answer by calling a tool."


async def main() -> int:
    setup_logging("info")
    get_logger("httpx").setLevel(logging.WARNING)
    get_logger("httpx2").setLevel(logging.WARNING)
    client = get_ai_client(AISettings(), get_logger("assistant.ai"))
    try:
        resp = await client.chat(
            system=SYSTEM,
            messages=[Message(role="user", text="what is my balance?")],
            tools=tool_definitions("idle"),
            tool_choice="required",
        )
    except ChatError as exc:
        print(f"FAIL provider={client.provider} model={client.model} {exc.status} {exc.code}")
        return 1
    calls = [(c.name, c.arguments) for c in resp.tool_calls]
    ok = any(name == "show_balance" for name, _ in calls)
    print(
        f"{'PASS' if ok else 'FAIL'} provider={client.provider} model={client.model} "
        f"finish_reason={resp.finish_reason} tool_calls={calls} usage={resp.usage}"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
