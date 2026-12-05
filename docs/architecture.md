Target: prototype

# Architecture: MFS Next (bkash-ai)

## 1. Decisions
- Target: prototype (user, 2026-12-02). Demo only, no real money, local `docker compose up`.
- Storage level: 4 for the ledger (SQLite in `mfs/`), because R-01 needs balances and history to survive a restart; level 3 (server memory in `assistant/`) for chat state: the LangGraph in-memory checkpointer, which may be lost on restart.
- User answers: stack named by the user (prompt_log 2026_12_01): React web, a Python service as MCP client, a Go MFS service as MCP server. Target prototype; on any open choice take the recommended option (prompt_log 2026_12_02).
- Decisions taken by the architect under that rule (each is the recommended option):
  - Auth: none (prototype). The demo customer picker (R-02) stands in for sign-in. The demo PIN (R-05) is checked by `mfs/`.
  - AI provider Anthropic, model `claude-haiku-4-5` (fast, cheap, strong tool calling). Data sent: chat text only, all demo data.
  - Changed: 2026-12-02 no vendor lock (user request): provider chosen by env `LLM_PROVIDER` = `openrouter` (OpenAI-compatible API) or `anthropic`.
  - Changed: 2026-12-02 user decision: default provider `openrouter` (was `anthropic`), default OpenRouter model `google/gemma-4-31b-it:free` (a free model; was `anthropic/claude-haiku-4.5`), chosen from the live OpenRouter model list: ids ending `:free` whose `supported_parameters` include `tools` and `tool_choice`; an instruct model with native function calling and a 256K context. Anthropic stays fully supported with `LLM_PROVIDER=anthropic`. Note: free models must support `tools`, have tight rate limits, and the upstream may log prompts (demo data only). Rejected: LangChain as the switch layer (stack-defaults: never add it only to call one model); LiteLLM (extra dependency for two adapters we can write in ~150 lines).
  - Changed: 2026-12-03 user decision (final; supersedes the same-day Nemotron note): OpenRouter model `openrouter/free`, the Free Models Router, which picks an available free model per request and routes only to models that support tools. Reason: `google/gemma-4-31b-it:free` was rate-limited upstream (429) on tool calls. Live smoke passed: balance card; send 50 to Rafiq Ahmed, Confirm, PIN, receipt, balance 50000 -> 45000. Trade-off: the model changes per call, so tool-calling quality varies; once, "send 50 taka to Rafiq Ahmed" got no tool call and the unclear reply. The money safeguards (deterministic confirm words, PIN) do not depend on the model and held. Mitigation: one retry of round 1 when it returns no tool call (contracts/ai.md, Interpret node; T-20). Tested pinned alternative: `nvidia/nemotron-3-ultra-550b-a55b:free` (passed the same smoke; set `LLM_MODEL` to pin it for steadier tool calls). Set by `LLM_MODEL` in the root `.env`; T-20 makes `openrouter/free` the code default in `assistant/ai/llm/factory.py`.
  - Changed: 2026-12-02 user decision: AI runtime `langgraph` (was `direct`: bounded tool loop plus a hand-written flow engine). Signals (R-IDs): multi-step workflows whose later steps depend on earlier ones and that branch, switch and loop (R-03, R-04, R-06, R-07, R-08); a human decision mid-run that resumes at the same point: confirmation (R-05) and PIN (R-05); state kept between user messages (R-03 switching and queued actions, R-05); a step that must not be redone on retry: execution (R-05, R-10). Plain `langgraph`, no LangChain: nodes call our `LLMClient` (T-17) and `mcp_client` directly. Rejected: `langgraph+langchain` (nothing needs a LangChain component; a provider layer already exists).
  - Checkpointer: `InMemorySaver` (ships with `langgraph`), one thread per conversation (`thread_id` = `conversation_id`). Chosen over `langgraph-checkpoint-sqlite` because the assistant has no database and prototype chat state may be lost on restart (storage level 3). Swapping is one factory (`ai/graph/checkpoint.py`).
  - PIN safety: the PIN never enters graph state or a checkpoint. `submit_pin` stores it in a one-shot in-process vault and resumes the graph with only a random ticket; the `execute` node takes the PIN out of the vault.
  - Money in JSON and storage is integer poisha (`*_poisha`); the LLM speaks whole taka.
  - Fees and operator lookup are computed once, in `mfs/ledger/`.
  - Sending to an agent number counts as "no bkash account" (R-06 wording); the stories do not say otherwise.
- Phone app (R-11, user stack direction prompt_log 2026_12_05; Changed: 2026-12-05): React Native with Expo in `mobile/`, Android first, iOS from the same code. Not a WebView or Capacitor wrapper. The web app, backend and both contracts stay unchanged. Decisions taken by the architect (each the simplest option):
  - Code sharing: copy, not a shared package. `mobile/src/lib/` copies the pure TypeScript of `web/src/lib/` (`api/types.ts`, `api/client.ts`, `money.ts`, `format.ts`, `errors.ts`) and the pure helpers in `web/src/components/` (`cards/action-info.ts`, `cards/processing.ts`, `chat/composer-mode.ts`, the `ACTIONS` data of `settings/actions.tsx`). Each copied file starts with `// Copied from web/<path>; contracts/api.md is the source of truth.` A pnpm workspace was rejected: it would change the web Docker build context and lock file. UI components are rewritten in React Native; they mirror the web components and `design/app/` screens (no new design files).
  - Session: `customer_id` and the server address override persist in `@react-native-async-storage/async-storage`; the `conversation_id` lives in memory only, so every cold start creates a new conversation for the stored customer (an unfinished action is never resumed, as R-02 switching). No token exists, so `expo-secure-store` is not needed.
  - Server address: `EXPO_PUBLIC_API_URL` (baked in at bundle time) is the default; the "demo unreachable" screen lets the presenter change it, stored on the phone, so one APK works on any Wi-Fi (R-11 "pointing it at the demo service").
  - Plain HTTP on the LAN: Android `usesCleartextTraffic` via `expo-build-properties`; iOS `NSAllowsArbitraryLoads` in `app.json`. Prototype only (section 12).
  - Network retry (R-11): each request times out after 60 s (the assistant may retry the LLM). A failed message or PIN shows "The demo is not reachable" with Try again, which re-sends the same request. Money cannot move twice: the PIN resumes the graph once and `execute_transaction` is idempotent; a re-sent PIN after a lost reply gets 409 NO_PENDING_PIN, and the app then reloads the balance (GET customer) and says the payment was already handled.
  - Backend impact: none. Native `fetch` is not subject to CORS, so `CORS_ORIGINS` is unchanged. `assistant` is already published on host port 8001 on all interfaces, so the emulator (`10.0.2.2`) and a phone on the same Wi-Fi (host LAN IP) reach it.
- Assumptions: one presenter at a time; English only; one `assistant` worker process (chat state in memory).

## 2. Stack
- Backend: two services, mixed languages, because the user asked for MCP between a Python client and a Go MFS server.
  - `assistant/`: FastAPI (Python 3.12+) - AI and API-first; the web talks only to it.
  - `mfs/`: Go + Echo v5 - ledger and MCP server (`/mcp`, streamable HTTP). Rejected: one FastAPI service (simpler, but drops the user's MCP split); Django (no back office needed).
- Web: Next.js (App Router), React, TypeScript, Tailwind, pnpm.
- Mobile (R-11): Expo (latest stable SDK at scaffold time, versions pinned by `npx expo install`), React Native, TypeScript, Expo Router, NativeWind (Tailwind classes, the web's design tokens), pnpm with `node-linker=hoisted` in `mobile/.npmrc`. Keyboard: React Native `KeyboardAvoidingView` (`behavior="padding"`) and `react-native-safe-area-context`. Storage: `@react-native-async-storage/async-storage`. Runs in Expo Go during development; the installable Android app is an EAS `preview` build (internal distribution, APK). Rejected: Capacitor or a WebView (user: not a wrapped web app); a dev client build (no custom native module needs it).
- Database: SQLite (`modernc.org/sqlite`) in `mfs/`, file in the `mfs-data` named volume. sqlc + golang-migrate.
- Auth: none (prototype). Demo PIN 12345 per customer, checked by `mfs/`.
- AI provider: switchable, `LLM_PROVIDER=openrouter` (default, `openai` SDK with `base_url`, model `openrouter/free` (OpenRouter Free Models Router; the free model varies per request), via `LLM_MODEL` and, after T-20, the code default (Changed: 2026-12-03, see section 1)) or `anthropic` (`anthropic` SDK, `claude-haiku-4-5`) or `xai` (Grok, `openai` SDK with `base_url` `https://api.x.ai/v1`, `grok-4.3`; Changed: 2026-12-05 user request) or `ollama` (local models via Ollama's OpenAI-compatible endpoint on the host, `qwen2.5:7b`, no key) or `openai_compatible` (any OpenAI-compatible endpoint, `LLM_BASE_URL` + `LLM_MODEL` + optional `LLM_API_KEY`) (both Changed: 2026-12-05 user request); `LLM_MODEL` overrides. One factory `get_ai_client()` in `assistant/ai/llm/`; details in `contracts/ai.md`, Provider abstraction.
- AI runtime: langgraph (plain, no LangChain) - R-03, R-04, R-05, R-06, R-07, R-08, R-10 (user decision 2026-12-02). Python backend, so `assistant/` stays FastAPI. Packages: `langgraph` (includes the in-memory checkpointer). Details: `contracts/ai.md`, Workflow graph.
- Containers and hosting: Docker Compose, local only. `mobile/` is not containerized: it runs on the phone or emulator and calls `assistant` on host port 8001.

## 3. Repo layout
- Mode: several services, mixed languages - user's MCP split (Python client, Go server).
- Backend roots: `assistant/` (one-service FastAPI layout), `mfs/` (one-service Go layout). No shared code, no root `internal/`.
- External services: none. The provider SDK is used only inside `assistant/ai/`.
- MCP: `assistant/mcp-client/` (import `mcp_client`), `mfs/mcp-server/` (package `mcpserver`). R-01..R-10.
- Web root: `web/`. Mobile root: `mobile/` (R-11), its own pnpm project, no workspace with `web/`.
- Dockerfiles: `assistant/`, `mfs/`, `web/` - written by devops-engineer (T-06). None for `mobile/`.
```
assistant/                 # Python, FastAPI, port 8000, no database
  main.py                  # app, routers, wiring (MCP client, AI engine)
  config.py                # only place that reads env
  logger.py                # only place that creates a logger
  errors.py                # contract error format, exception handlers
  customers/               # router.py, service.py, schemas.py (customers, settings, demo reset)
  conversations/           # router.py, service.py, schemas.py (chat, PIN)
  ai/                      # service.py (ChatEngine), tools, guardrails, prompts, replies, store (registry)
    graph/                 # state.py, deps.py, builder.py, routing.py, checkpoint.py, pin_vault.py, nodes_input.py, nodes_read.py, nodes_action.py, nodes_pay.py
    llm/                   # types.py, base.py (LLMClient), factory.py (get_ai_client), anthropic_provider.py, openrouter_provider.py (OpenRouter + xAI), fake.py
  mcp-client/              # uv workspace member, src/mcp_client/: client.py, http.py, fake.py
  tests/  pyproject.toml  uv.lock  Dockerfile  .env.example  README.md
mfs/                       # Go, Echo v5, port 8080, internal only
  main.go                  # wiring, subcommands serve | migrate | seed, graceful shutdown
  config.go  logger.go
  database.go              # data layer: open SQLite, migrate runner
  migrations/  seed/       # data layer
  queries/  gen/  sqlc.yaml
  ledger/                  # service.go, types.go, fees.go, operator.go
  mcp-server/              # package mcpserver: ToolProvider, tools, /mcp handler
  go.mod  Dockerfile  .env.example  README.md
web/                       # Next.js; src/app, src/components, src/lib/{api,config.ts,logger.ts}
mobile/                    # Expo, React Native (R-11)
  app/                     # Expo Router: _layout.tsx, index.tsx (picker, 01), chat.tsx (02-15, 18-22), settings.tsx (16, 17)
  src/components/          # RN components mirroring web/src/components (cards/, chat/, picker/, settings/, Header)
  src/lib/                 # api/ (types.ts, client.ts copied), config.ts (only env reader), logger.ts, session.ts (AsyncStorage), money.ts, format.ts, errors.ts
  app.json  eas.json  babel.config.js  metro.config.js  tailwind.config.js  global.css  .npmrc  package.json  pnpm-lock.yaml  .env.example  AGENTS.md
compose.yaml  docs/  contracts/  tests/
```
- Rules: feature folders never import each other. Only `assistant/ai/llm/anthropic_provider.py` imports `anthropic` and only `assistant/ai/llm/openrouter_provider.py` imports `openai`; the rest of the code uses the neutral types in `ai/llm/types.py`. Only `assistant/ai/graph/` and `assistant/ai/service.py` import `langgraph`. Only `assistant/mcp-client/` imports `mcp`. `mcp-client/` and `mcp-server/` import nothing from their service. Packages get config and logger through constructors. `assistant` endpoints that touch MCP or the AI engine are `async def` (the `mcp` SDK is async); others plain `def`.

## 4. Commands
- assistant (in `assistant/`): `uv sync` | `uv run uvicorn main:app --reload` | `uv run pytest` | `uv run ruff check .` and `uv run ruff format --check .`
- mfs (in `mfs/`): `go mod download` | `sqlc generate` | `go run . migrate` | `go run . seed` | `go run . serve` | `go test -race ./...` | `golangci-lint run` and `gofmt -l .` (prints nothing) | `go build ./...` | new migration: `migrate create -ext sql -dir migrations -seq <name>`
- web (in `web/`): `pnpm install` | `pnpm dev` | `pnpm lint` | `pnpm exec tsc --noEmit` | `pnpm build`
- mobile (in `mobile/`): `pnpm install` | `pnpm expo start` (Expo Go: press `a` for the Android emulator or scan the QR code) | `pnpm lint` (`expo lint`) | `pnpm exec tsc --noEmit` | `pnpm exec expo-doctor` | Android APK: `pnpm exec eas build -p android --profile preview` (needs `eas login`, a free Expo account)
- Whole stack (root): `docker compose up --build -d` | `docker compose down` (Podman: `podman compose ...`, same files). E2E (in `tests/e2e/`): `pnpm exec playwright test`

## 5. Data model (`mfs/` only; columns in `docs/schema.md`, database-engineer)
- Account: a demo customer or agent; name, unique 11-digit number, balance, demo PIN - R-01, R-02, R-07 - has many Transaction.
- Transaction: one completed money movement (send, cash out, recharge) with amount, fee, counterparty or phone and operator, auto-approved flag, idempotency key, public code `TX` + 8 chars - R-01, R-05..R-10 - belongs to Account (sender), optional Account (receiver).
- AutoApproveSetting: per customer per action (send_money, cash_out, mobile_recharge) on/off - R-10 - belongs to Account.
- Owner of user data: Account (customer). No users table: no auth.

## 6. Auth
- Sign-in: none (prototype). The web keeps the chosen `customer_id` in `localStorage`, the phone app in AsyncStorage; the API trusts it.
- Accounts created by: the seed only. Roles: none. Sessions: none. Recovery: none.
- PIN: every money action needs the demo PIN (12345), sent only to `POST /v1/conversations/{id}/pin`, never to the LLM, never logged. 3 tries per transaction (R-05).

## 7. API conventions
- Web -> assistant: REST, base `http://localhost:8001` under Compose (`http://localhost:8000` outside Compose), prefix `/v1`. Contract: `contracts/api.md`.
- Phone app -> assistant: the same REST endpoints, unchanged. Base URL from `EXPO_PUBLIC_API_URL`: Android emulator `http://10.0.2.2:8001`; a phone on the same Wi-Fi `http://<host LAN IP>:8001` (the host firewall must allow port 8001); overridable in the app.
- assistant -> mfs: MCP tools over streamable HTTP at `http://mfs:8080/mcp`. Contract: `contracts/api.md`, section MFS MCP tools.
- Error format (one shape): `{ "error": { "code": "STRING_CODE", "message": "human text", "details": [] } }`. MCP tool errors carry the same `code` in the tool result.
- Pagination: none (history max 10). AI contract: `contracts/ai.md`.

## 8. Data flow
- Balance: written only by `mfs` `execute_transaction` and the seed, in one SQLite transaction with the Transaction row. Read through `get_customer`. Web refreshes the header from every chat reply's `balance_poisha`.
- Fee: `mfs/ledger/fees.go`. send 0; recharge 0; cash out = round_half_up(amount_poisha * 185 / 10000).
  - Example: cash out 100tk = 10000 poisha -> fee 185 (1.85tk); balance 50000 -> 39815 (398.15). Agent +10000.
  - Edge: cash out 495tk -> fee round(915.75)=916 -> total 50416 > 50000 -> INSUFFICIENT_BALANCE (R-07).
- Operator: `mfs/ledger/operator.go` from the first 3 digits: 017, 013 Grameenphone; 019, 014 Banglalink; 018, 016 Robi/Airtel; 015 Teletalk; else invalid (R-08).
- Idempotency: each pending action has an `action_id` (UUIDv7) sent as `idempotency_key`; a repeat returns the first receipt, money moves once (R-05).
- Chat state: the LangGraph checkpoint of thread `conversation_id` (in-memory `InMemorySaver`), written after every graph step; `ai/store.py` keeps only the registry (conversation id -> customer id, per-conversation lock, max 100, least recently used dropped together with its thread). Switching customer starts a new conversation (R-02). The PIN is never in a checkpoint.
- Reset: `POST /v1/demo/reset` -> `mfs` `reset_demo` wipes and re-seeds in one transaction; every conversation and its checkpoint thread are dropped (R-01).

## 9. Logging
- Structured JSON, one line per entry. Levels: debug, info, warn, error.
- Every request log: request_id, method, path, status, duration_ms. `assistant` sends `X-Request-ID` to `mfs`.
- `mfs` logs each processing step ("Verifying PIN", "Processing payment", "Payment processed") with the transaction code.
- Never log PINs, API keys, prompts, LLM responses, or checkpoint contents. Rejected tool calls are logged by tool name only (warn).

## 10. Config
- Environment variables, loaded and validated once at startup (`assistant/config.py`, `mfs/config.go`). Fail fast if a required one is missing.
- Required variables are listed in each root's `.env.example`. Secrets are never committed.

## 11. Runtime services
- One `compose.yaml` at the repo root starts every service.
- mfs: build `mfs/` - port 8080, internal only (not published) - env: DATABASE_URL (`file:/data/mfs.db`), SEED_MODE (`demo`), PORT, LOG_LEVEL - volume `mfs-data:/data` - health: GET /health - start: `migrate`, `seed` (only when the database is empty), `serve`.
- assistant: build `assistant/` - container port 8000, host 8001 (`8001:8000`) - env: MFS_MCP_URL (`http://mfs:8080/mcp`), LLM_PROVIDER, LLM_MODEL, ANTHROPIC_API_KEY, OPENROUTER_API_KEY, OPENROUTER_BASE_URL, XAI_API_KEY, XAI_BASE_URL, LLM_TIMEOUT_SECONDS, LLM_MAX_RETRIES, CORS_ORIGINS (default `http://localhost:3001`), LOG_LEVEL - health: GET /health - start: `uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1` - depends on mfs healthy.
- web: build `web/` - container port 3000, host 3001 (`3001:3000`) - build arg: NEXT_PUBLIC_API_URL (default `http://localhost:8001`, baked in at build time) - health: GET / - depends on assistant healthy. Open http://localhost:3001.
- Host ports: Changed: 2026-12-03 (T-06) host 3000 and 8000 are used by another project on the dev host, so web is 3001 and assistant 8001; mfs is not published. To change a host port edit `compose.yaml`; changing the assistant port also needs `NEXT_PUBLIC_API_URL` and `CORS_ORIGINS` in the root `.env`, then a rebuild of web.
- Compose build contexts are `./mfs`, `./assistant`, `./web` (mixed languages, no shared code). Secrets come from a root `.env` (gitignored; `.env.example` committed), not from `assistant/.env`.
- Local: `docker compose up --build` (or `podman compose up --build`; both must work, Changed: 2026-12-03 user runs Podman). Host: local only. No `db` service (SQLite).
- mobile: not in Compose (Changed: 2026-12-05, R-11). Start the stack, then `pnpm expo start` in `mobile/`. env: `EXPO_PUBLIC_API_URL` (`mobile/.env`, default `http://10.0.2.2:8001`). Compose is unchanged.

## 12. Limits
- Pretend money only. Anyone can act as any customer; every PIN is 12345 and shown on screen.
- An unfinished chat (including a payment waiting for its PIN) is lost if the assistant restarts; balances and history are kept.
- Needs an internet connection and an API key for the chosen provider (Anthropic or OpenRouter) for chat; without it the chat replies "assistant unavailable". Through OpenRouter, chat text also passes through OpenRouter, and a model without tool calling will not work. With `openrouter/free` the model varies per message, so now and then a clear request gets "Sorry, I didn't get that" and must be repeated; payments still always need Confirm and the PIN.
- One presenter at a time; not built for many users.
- Phone app (R-11): the phone must be on the same Wi-Fi as the demo computer (or use the Android emulator); traffic is plain HTTP; it is installed directly as an APK, not from a store; tested on Android only, iPhone builds are untested. Reopening the app keeps the chosen customer but starts a fresh chat.

## 13. Upgrade path
- mvp: real sign-in and server-side sessions instead of a trusted `customer_id`; hash PINs with argon2id; PostgreSQL instead of SQLite (rewrite migrations and sqlc queries); chat state in a durable checkpointer (`langgraph-checkpoint-sqlite` or `-postgres` instead of `InMemorySaver`, one factory change); authenticate `/mcp`; HTTPS host. Phone app: HTTPS API URL (drop cleartext and `NSAllowsArbitraryLoads`), a sign-in token in `expo-secure-store`, store builds with EAS Submit.
