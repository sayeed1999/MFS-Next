# Flow
- Stage: MVP
- Designed: R-01, R-02, R-03, R-04, R-05, R-06, R-07, R-08, R-09, R-10
- Open handoffs: -
- QA: stale

- Ship: none

## Decisions made on the user's behalf
(User instruction 2026-12-02: "for clarifications, choose the most appropriate one for prototyping i will review at last.")
- T-01 (database-engineer): prototype decisions D1-D8 recorded in docs/schema.md (UTC text timestamps, case-insensitive unique names, limits/fees enforced in DB, fixed seed UUIDs, etc.).

## Log
- T-01 built (database-engineer).
- T-02 built (backend-engineer). Decisions in mfs/README.md (stateless streamable HTTP /mcp, strict arg validation, +06:00 timestamps).
- T-03 built (backend-engineer). Decisions in assistant/README.md (CORS_ORIGINS accepts comma list, no retry on timeouts, httpx2 dep).
- T-05 built (frontend-engineer). Lint, tsc, build pass; ApiError mapping verified by code reading only. Prototype decisions: bk-* tokens in Tailwind 4 @theme, header chip only when customer_id in localStorage, apiUrl defaults to http://localhost:8000, NETWORK_ERROR code (status 0) added client-side.
- T-04 built (ai-engineer). pytest 28 passed, 1 skipped; ruff clean. NOT VERIFIED: live Anthropic calls (no API key). Decisions in assistant/ README/tasks: action tools return NOT_IMPLEMENTED until T-09, submit_pin 409 until T-10, failed turns do not persist state, money shown as "500 tk".
- T-06 written, NOT VERIFIED (status blocked: Docker not installed on this machine). Per user override, Dockerfiles and .dockerignore were written by the engineers (web: frontend-engineer; mfs and assistant: backend-engineer), not devops-engineer. devops-engineer wrote root compose.yaml and .env.example. Only static checks done (YAML parses, no secrets in files). Build, health, restart and volume acceptance checks pending Docker.
- Note: copying .env.example unedited sets ANTHROPIC_API_KEY=change-me; chat would error at the Anthropic call instead of "assistant unavailable" (stack still healthy). assistant/Dockerfile sets ANTHROPIC_API_KEY="" default so it starts without a key.
- Blocker (user action): install and start Docker Desktop, then run `docker compose up --build -d` and re-run devops-engineer on T-06 to verify.
- QA set to stale (engineer output changed).
- Runtime change (architect, 2026-12-02, user decision): AI runtime `direct` -> `langgraph` (plain, in-memory checkpointer, confirmation and PIN as interrupts). Updated docs/architecture.md, contracts/ai.md, README, assistant/README.md. New task T-18 (graph foundation); T-09, T-10 rewritten as graph nodes; T-08, T-11 now depend on T-18. T-04 stays built (code is refactored by T-18); T-17 stays in-progress. No handoffs, no blockers.
