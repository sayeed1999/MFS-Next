# assistant

FastAPI service the web talks to. Runs the chat engine (`ai/`: a LangGraph workflow in `ai/graph/`, in-memory checkpointer, confirmation and PIN as interrupts) and calls the MFS service only through MCP (`mcp-client/`).
See `docs/architecture.md` sections 3, 4 and 11, `contracts/api.md`, `contracts/ai.md`.

Run from this folder: `uv sync`, then `uv run uvicorn main:app --reload` (needs `mfs` running and a `.env` from `.env.example`).

Without a `.env`: `uv run --env-file .env.example uvicorn main:app`. Missing `MFS_MCP_URL` exits at startup with a config error.

Tests: `uv run pytest`. The live MCP test runs only with `MFS_TEST_URL` set to a running mfs, e.g. `MFS_TEST_URL=http://localhost:8080/mcp uv run pytest`.

## Environment (`config.py` is the only reader; template in `.env.example`)
- `MFS_MCP_URL` (required), `MFS_TIMEOUT_SECONDS` (default 5), `CORS_ORIGINS`, `LOG_LEVEL`.
- `LLM_PROVIDER`: `openrouter` (default, user decision 2026-12-02), `anthropic`, `xai` (Grok; `grok` is accepted as an alias), `ollama` (local models, no key), or `openai_compatible` (any OpenAI-compatible API; alias `openai`); trimmed and lower-cased. Any other value stops the service at startup with a config error naming the allowed values. Switching provider is an env change and a restart, no code change.
- `LLM_MODEL`: empty = provider default (`openrouter`: `openrouter/free`, the OpenRouter Free Models Router, which picks a free tool-capable model per request; `anthropic`: `claude-haiku-4-5`; `xai`: `grok-4.3`; `ollama`: `qwen2.5:7b`; `openai_compatible`: no default, `LLM_MODEL` and `LLM_BASE_URL` are required or the service refuses to start). The model must support tool calling. Free OpenRouter models need `tools` support, have tight rate limits, and may log prompts.
- Live smoke test (opt-in, needs network and the key; never part of `uv run pytest`): `uv run --env-file ../.env python -m scripts.llm_smoke` (prints PASS/FAIL, provider, model, tool calls, usage; never the key).
- `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY`, `XAI_API_KEY`: only the key of the selected provider is used. Empty: the service starts and `/health` is 200, but chat answers 502 `AI_PROVIDER_ERROR` ("assistant unavailable").
- `OLLAMA_BASE_URL` (default `http://localhost:11434/v1`; compose sets `http://host.docker.internal:11434/v1`), `OLLAMA_TIMEOUT_SECONDS` (default 120; used when larger than `LLM_TIMEOUT_SECONDS`, since a local model load is slow). `LLM_BASE_URL`, `LLM_API_KEY` for `openai_compatible` (the key is optional: local servers need none).
- `OPENROUTER_BASE_URL` (default `https://openrouter.ai/api/v1`), `XAI_BASE_URL` (default `https://api.x.ai/v1`), `LLM_TIMEOUT_SECONDS` (default 20, 503 `AI_PROVIDER_TIMEOUT`), `LLM_MAX_RETRIES` (default 2, SDK retries only).
- Provider code lives in `ai/llm/`: `get_ai_client()` in `factory.py` picks `AnthropicClient`, `OpenRouterClient`, `XAIClient`, `OllamaClient` or `OpenAICompatibleClient` (the last four share one OpenAI-compatible adapter in `openrouter_provider.py`; the last two also recover tool calls that small models write as JSON text); the rest of the code uses only the neutral types in `ai/llm/types.py`. Tests use `ai.llm.fake.FakeLLMClient` and never call a provider.

## Decisions (T-03, prototype)
- `CORS_ORIGINS` accepts a JSON list or a comma list, because env loaders (uv, shells) strip the inner quotes of `["..."]`.
- A wrong method on a known path returns 404 NOT_FOUND (the contract has no 405 code).
- The MCP client uses the handshake (`mode="legacy"`) the Go SDK speaks, no response cache, one session per call; a timeout is not retried (only connection errors are), so a slow money call is never sent twice.
- JSON-RPC invalid-params errors from mfs (bad args, unknown tool on the server) map to `MfsError("VALIDATION_ERROR")`; other protocol errors to `INTERNAL_ERROR`.
- uvicorn's access log is off; the request middleware writes the one JSON line per request.
