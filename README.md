# MFS-Next

The project is developed using: [aidlc-agent-crew](https://github.com/sayeed1999/aidlc-agent-crew)

The prototype mockups are deployed in: [MFS-Next](https://sayeed1999.github.io/mfs-next/index.html)

## Run locally (prototype, no real money)
- Copy `.env.example` to `.env`. Pick the AI provider with `LLM_PROVIDER`: `openrouter` (default, user decision; free model `google/gemma-4-31b-it:free`) or `anthropic`, and set its key (`OPENROUTER_API_KEY` or `ANTHROPIC_API_KEY`). No code change is needed to switch (T-17). Free OpenRouter models have tight rate limits and may log prompts.
- `docker compose up --build` then open http://localhost:3000.
- Services: `web` (3000) -> `assistant` (8000, FastAPI, AI engine, MCP client) -> `mfs` (internal, Go, SQLite ledger, MCP server).
- Design: `docs/architecture.md`, `contracts/api.md`, `contracts/ai.md`. Tasks: `docs/tasks.md`.

## How it works

### Big picture
```mermaid
flowchart LR
    U([Customer]) --> W["web<br/>Next.js :3000"]
    W -- "REST /v1" --> A["assistant<br/>FastAPI :8000<br/>AI engine + MCP client"]
    A -- "tool calls" --> L[["LLM: Anthropic or OpenRouter<br/>(LLM_PROVIDER)<br/>interprets only"]]
    A -- "MCP /mcp<br/>(internal only)" --> M["mfs<br/>Go :8080<br/>MCP server"]
    M --> D[("SQLite ledger<br/>mfs-data volume")]
```
- The browser only talks to `assistant`. `mfs` is not reachable from outside Docker.
- The LLM **never** sees or calls MFS tools. It only picks from 8 safe chat tools. The assistant runs them and calls `mfs` itself.
- Money lives only in `mfs` (integer poisha). Chat state lives in `assistant` memory and is lost on restart.

### What happens to one chat message
```mermaid
flowchart TD
    S([User message]) --> P{"Pre-router<br/>(no LLM)"}
    P -- "awaiting PIN" --> PIN["Ask for PIN<br/>or cancel"]
    P -- "plain yes / no / pick" --> H
    P -- "anything else" --> LLM["LLM picks tool(s)<br/>only tools allowed in this state"]
    LLM -- "no tool call" --> CL["Ask to rephrase"]
    LLM -- "tool call" --> G{"Guardrails<br/>allowed? valid args?"}
    G -- "not allowed<br/>e.g. delete_codebase" --> REJ["Reject + log name<br/>'I can't do that' + help"]
    G -- "unsure" --> CL
    G -- "ok" --> H["Run handler<br/>(may call mfs over MCP)"]
    H --> F["Fill ALL slots found<br/>receiver / agent / phone / amount"]
    F --> Q{"Anything still<br/>missing or invalid?"}
    Q -- "yes" --> ASK["Ask only the FIRST<br/>missing one"]
    Q -- "no" --> AA{"Auto-approve on<br/>and one-shot command?"}
    AA -- "no" --> CONF["Show summary<br/>'Confirm?'"]
    AA -- "yes" --> PINREQ["Show PIN pad"]
    CONF -- "yes" --> PINREQ
    PINREQ --> EX["PIN step (no LLM)<br/>mfs execute_transaction"]
    EX --> R([Receipt + new balance])
```
- **Clarify, never guess:** unsure or no tool call means "please rephrase". No action starts on a guess.
- **Reject what isn't allowed:** only tools on the list for the current state can run. Anything else (delete code, drop DB, touch another account) is refused and logged.
- **Many answers in one message:** "rafiq ahmed, 100tk" fills both receiver and amount, so the amount question is skipped.
- **Bounded loop:** at most 5 LLM rounds and 8 tool calls per message.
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
    Note over A: Pre-router catches "confirm"<br/>no LLM call
    A-->>W: PIN pad (3 tries)
    U->>W: enters PIN
    W->>A: POST /v1/conversations/{id}/pin
    Note over A,M: PIN never goes to the LLM or logs
    A->>M: execute_transaction(pin, idempotency_key)
    M-->>A: receipt TX..., new balance
    A-->>W: processing steps + receipt
```
- The LLM is used only to understand text. Confirm and PIN go straight from the assistant to `mfs`.
- `idempotency_key` means a retried request returns the same receipt. Money moves once.
- A wrong PIN uses up one of 3 tries. At 0 the payment is cancelled.
