# assistant

FastAPI service the web talks to. Runs the chat engine (`ai/`) and calls the MFS service only through MCP (`mcp-client/`).
See `docs/architecture.md` sections 3, 4 and 11, `contracts/api.md`, `contracts/ai.md`.

Run from this folder: `uv sync`, then `uv run uvicorn main:app --reload` (needs `mfs` running and a `.env` from `.env.example`).
