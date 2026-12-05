# MFS-Next

The project is developed using: [aidlc-agent-crew](https://github.com/sayeed1999/aidlc-agent-crew)

The prototype mockups are deployed in: [MFS-Next](https://sayeed1999.github.io/mfs-next/index.html)

## Run locally (prototype, no real money)
- Create `.env` from a ready-made example, each with step-by-step setup at the top:
  - OpenRouter (cloud, free models, needs a key): `cp .env.example.openrouter .env`
  - Ollama (local model, no key): `cp .env.example.ollama .env`
  - Other providers: `.env.example` lists every setting (see [Choosing the AI provider](#choosing-the-ai-provider)).
- `podman compose up --build` (or `docker compose up --build`), then open http://localhost:3001. Stop with `podman compose down` (the ledger stays in the `mfs-data` volume).
- Services: `web` (host 3001 -> 3000) -> `assistant` (host 8001 -> 8000, FastAPI, LangGraph AI workflow, MCP client) -> `mfs` (internal 8080, Go, SQLite ledger, MCP server). Change the host ports in `compose.yaml`; if you change the assistant port, set `NEXT_PUBLIC_API_URL` and `CORS_ORIGINS` in `.env` to match.
- Design: `docs/architecture.md`, `contracts/api.md`, `contracts/ai.md`. Tasks: `docs/tasks.md`.

## Choosing the AI provider
Set these in the root `.env`, then restart the stack. Switching needs no code change (T-17). Only the key of the selected provider is used; with no key, chat replies "assistant unavailable".

| Provider | `LLM_PROVIDER` | `LLM_MODEL` (empty = default) | Key |
|---|---|---|---|
| OpenRouter (default) | `openrouter` | `openrouter/free` | `OPENROUTER_API_KEY` |
| Anthropic | `anthropic` | `claude-haiku-4-5` | `ANTHROPIC_API_KEY` |
| xAI Grok | `xai` (or `grok`) | `grok-4.3` | `XAI_API_KEY` |
| Ollama (local, free) | `ollama` | `qwen2.5:7b` | none |
| Any OpenAI-compatible API | `openai_compatible` (or `openai`) | required | `LLM_API_KEY` (+ `LLM_BASE_URL`) |

Example, Grok:
```
LLM_PROVIDER=xai
LLM_MODEL=grok-4.3
XAI_API_KEY=<your key>
```

- The model must support tool calling.
- OpenRouter: `openrouter/free` picks a free tool-capable model per request, so quality varies per message; set `LLM_MODEL=nvidia/nemotron-3-ultra-550b-a55b:free` to pin a tested model. Free models have tight rate limits and may log prompts.
- Grok: `grok-4.3` is tied for the cheapest current Grok text model. If the assistant often replies "Sorry, I didn't get that", try `grok-4.20-0309-non-reasoning` (same price) or `grok-4.7` (stronger, costs more). `XAI_BASE_URL` defaults to `https://api.x.ai/v1`.
- Ollama (free, offline, runs on your machine):
  1. Install from https://ollama.com and start it (the app runs it in the background).
  2. `ollama pull qwen2.5:7b` (about 4.7 GB; needs about 8 GB free RAM). Smaller and faster but weaker: `qwen2.5:3b` or `llama3.2:3b`. Stronger: `qwen2.5:14b`.
  3. In `.env`: `LLM_PROVIDER=ollama` and `LLM_MODEL=qwen2.5:7b` (or empty). The container reaches the host at `http://host.docker.internal:11434/v1` (`OLLAMA_BASE_URL`).
  4. For a smooth demo: the system prompt plus tools need more than Ollama's small default context, so start Ollama with `OLLAMA_CONTEXT_LENGTH=8192` (Mac app: `launchctl setenv OLLAMA_CONTEXT_LENGTH 8192`, then restart Ollama). Keep the model loaded between messages with `OLLAMA_KEEP_ALIVE=1h` the same way. The first message after a model load can take 10-60 s; `OLLAMA_TIMEOUT_SECONDS` (default 120) allows for it.
  5. Small models sometimes write a tool call as JSON text; the `ollama` and `openai_compatible` adapters turn that back into a tool call (only for tool names offered in that request).
- Any OpenAI-compatible API (many have free tiers): `LLM_PROVIDER=openai_compatible`, `LLM_BASE_URL`, `LLM_MODEL` (both required, the service refuses to start without them), and `LLM_API_KEY`. Examples:
  - Groq: `LLM_BASE_URL=https://api.groq.com/openai/v1`, `LLM_MODEL=llama-3.3-70b-versatile`
  - Google Gemini: `LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/`, `LLM_MODEL=gemini-2.5-flash`
  - LM Studio on this machine: `LLM_BASE_URL=http://host.docker.internal:1234/v1`, no key
- After changing `.env`, recreate the assistant so it reads it: `podman compose up -d --force-recreate assistant`.
- If chat says "assistant unavailable", the assistant log line `AI_PROVIDER_ERROR` has `status_code`: 401 (or 400 on xAI) = wrong key, 404 = unknown model, 429 = rate limit / no credits.
- Check a provider before using the app (one live tool-calling request; prints PASS or FAIL):
  ```
  cd assistant && uv run --env-file ../.env python -m scripts.llm_smoke
  ```

## Phone app (R-11, Android first)
- A native Expo / React Native app in `mobile/`, the same demo as the web, talking to the same `assistant` API (host port 8001). Not in Compose.
- Start the stack, then in `mobile/`: copy `.env.example` to `.env` (`EXPO_PUBLIC_API_URL=http://10.0.2.2:8001` for the Android emulator, `http://<your LAN IP>:8001` for a phone on the same Wi-Fi), `pnpm install`, `pnpm expo start`, press `a` or scan the QR code with Expo Go.
- Installable APK: `pnpm exec eas build -p android --profile preview` (free Expo account). The server address can be changed inside the app.
- Money moved on the phone shows on the web and the other way round: both use the same `mfs` ledger.

## How it works

### Big picture
```mermaid
flowchart LR
    U([Customer]) --> W["web<br/>Next.js :3000"]
    U --> P["mobile<br/>Expo app (R-11)"]
    P -- "REST /v1" --> A
    W -- "REST /v1" --> A["assistant<br/>FastAPI :8000<br/>LangGraph workflow + MCP client"]
    A -- "tool calls" --> L[["LLM: Anthropic, OpenRouter or xAI<br/>(LLM_PROVIDER)<br/>interprets only"]]
    A -- "MCP /mcp<br/>(internal only)" --> M["mfs<br/>Go :8080<br/>MCP server"]
    M --> D[("SQLite ledger<br/>mfs-data volume")]
```
- The browser and the phone app only talk to `assistant`. `mfs` is not reachable from outside Docker.
- The LLM **never** sees or calls MFS tools. It only picks from 8 safe chat tools. The assistant runs them and calls `mfs` itself.
- Money lives only in `mfs` (integer poisha). Chat state lives in the `assistant` LangGraph checkpointer (in memory) and is lost on restart.

### What happens to one chat message
The assistant runs one LangGraph workflow per conversation. Its state is saved after every step, so a half-finished payment waits for the next message.
```mermaid
flowchart TD
    S([User message]) --> I{"Paused at<br/>confirm or PIN?"}
    I -- "yes: resume" --> W["Resume that step<br/>(yes / no / PIN / other text)"]
    I -- "no" --> P{"Pre-router<br/>(no LLM)"}
    P -- "plain yes / no / pick" --> H
    P -- "anything else" --> LLM["interpret: LLM picks tool(s)<br/>only tools allowed in this phase"]
    W -- "other text" --> LLM
    LLM -- "no tool call" --> CL["Ask to rephrase"]
    LLM -- "tool call" --> G{"Guardrails<br/>allowed? valid args?"}
    G -- "not allowed<br/>e.g. delete_codebase" --> REJ["Reject + log name<br/>'I can't do that' + help"]
    G -- "ok: becomes an intent" --> H["Graph nodes run it<br/>(may call mfs over MCP)"]
    H --> F["Fill ALL slots found<br/>ask only the FIRST missing"]
    F --> AA{"Auto-approve on<br/>and one-shot command?"}
    AA -- "no" --> CONF["Summary + 'Confirm?'<br/>graph PAUSES (interrupt)"]
    AA -- "yes" --> PINREQ["PIN pad<br/>graph PAUSES (interrupt)"]
    CONF -- "yes" --> PINREQ
    PINREQ -- "PIN resumes" --> EX["execute node (no LLM)<br/>mfs execute_transaction"]
    EX --> R([Receipt + new balance])
```
- **Clarify, never guess:** unsure or no tool call means "please rephrase". No action starts on a guess.
- **Reject what isn't allowed:** only tools on the list for the current phase can run. Anything else (delete code, drop DB, touch another account) is refused and logged.
- **Many answers in one message:** "rafiq ahmed, 100tk" fills both receiver and amount, so the amount question is skipped.
- **Bounded loop:** the LLM node makes at most 5 rounds and 8 tool calls per message. It only produces intents; graph nodes do the work.
- **Two pauses (interrupts):** confirmation and PIN. The only node that moves money, `execute`, can be reached only by resuming the PIN pause.
- **Replies are templates:** the LLM's own text is never shown to the user.

### Send money, step by step
```mermaid
sequenceDiagram
    autonumber
    actor U as Customer
    participant W as web
    participant A as assistant
    participant L as LLM
    participant M as mfs (MCP)

    U->>W: "send money to rafiq"
    W->>A: POST /v1/conversations/{id}/messages
    A->>L: message + state + allowed tools
    L-->>A: start_action(send_money, receiver="rafiq")
    A->>M: find_accounts("rafiq")
    M-->>A: 1 match: Rafiq Ahmed
    A-->>W: "How much?" + chips
    U->>W: "100"
    W->>A: POST .../messages
    A->>L: message + state (asking: amount)
    L-->>A: update_details(amount=100)
    A->>M: quote(send_money, 10000 poisha)
    M-->>A: fee 0, sufficient
    A-->>W: summary card "Should I confirm?"
    U->>W: "confirm"
    W->>A: POST .../messages
    Note over A: Graph is paused at the confirm step.<br/>"confirm" resumes it, no LLM call
    A-->>W: PIN pad (3 tries), graph pauses again
    U->>W: enters PIN
    W->>A: POST /v1/conversations/{id}/pin
    Note over A,M: PIN never goes to the LLM, logs or saved state
    A->>M: resume graph, execute_transaction(pin, idempotency_key)
    M-->>A: receipt TX..., new balance
    A-->>W: processing steps + receipt
```
- The LLM is used only to understand text. Confirm and PIN go straight through the paused graph to `mfs`.
- `idempotency_key` means a retried request returns the same receipt. Money moves once.
- A wrong PIN uses up one of 3 tries. At 0 the payment is cancelled.
