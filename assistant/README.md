# assistant

FastAPI service the web talks to. Runs the chat engine (`ai/`) and calls the MFS service only through MCP (`mcp-client/`).
See `docs/architecture.md` sections 3, 4 and 11, `contracts/api.md`, `contracts/ai.md`.

Run from this folder: `uv sync`, then `uv run uvicorn main:app --reload` (needs `mfs` running and a `.env` from `.env.example`).

Without a `.env`: `uv run --env-file .env.example uvicorn main:app`. Missing `MFS_MCP_URL` exits at startup with a config error.

Tests: `uv run pytest`. The live MCP test runs only with `MFS_TEST_URL` set to a running mfs, e.g. `MFS_TEST_URL=http://localhost:8080/mcp uv run pytest`.

## Decisions (T-03, prototype)
- `CORS_ORIGINS` accepts a JSON list or a comma list, because env loaders (uv, shells) strip the inner quotes of `["..."]`.
- A wrong method on a known path returns 404 NOT_FOUND (the contract has no 405 code).
- The MCP client uses the handshake (`mode="legacy"`) the Go SDK speaks, no response cache, one session per call; a timeout is not retried (only connection errors are), so a slow money call is never sent twice.
- JSON-RPC invalid-params errors from mfs (bad args, unknown tool on the server) map to `MfsError("VALIDATION_ERROR")`; other protocol errors to `INTERNAL_ERROR`.
- uvicorn's access log is off; the request middleware writes the one JSON line per request.
