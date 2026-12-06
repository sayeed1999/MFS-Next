# MFS-Next

The project is developed using: [aidlc-agent-crew](https://github.com/sayeed1999/aidlc-agent-crew)

The prototype mockups are deployed in: [MFS-Next](https://sayeed1999.github.io/mfs-next/index.html)

## Run locally
Pick an LLM provider:

- **OpenRouter** (cloud, free models): get a key at https://openrouter.ai/keys, then `cp .env.example.openrouter .env` and paste the key into `OPENROUTER_API_KEY`.
- **Ollama** (local, no key): install https://ollama.com, run `ollama pull qwen2.5:7b`, then `cp .env.example.ollama .env`.
- **Anthropic** (cloud, paid): get a key at https://console.anthropic.com, then `cp .env.example .env` and set `LLM_PROVIDER=anthropic`, `LLM_MODEL=claude-haiku-4-5`, `ANTHROPIC_API_KEY=<your key>`.
- **xAI Grok** (cloud, paid): get a key at https://console.x.ai, then `cp .env.example .env` and set `LLM_PROVIDER=xai`, `LLM_MODEL=grok-4.3`, `XAI_API_KEY=<your key>`.

Then `docker compose up --build` and open http://localhost:3001.

## How it works

### Big picture
```mermaid
flowchart LR
    U([Customer]) --> W["web<br/>Next.js :3000"]
    U --> P["mobile<br/>Expo app (R-11)"]
    P -- "REST /v1" --> A
    W -- "REST /v1" --> A["assistant<br/>Python · FastAPI :8000<br/>LangGraph workflow + MCP client"]
    A -- "tool calls" --> L[["LLM: OpenRouter, Anthropic, xAI,<br/>Ollama or OpenAI-compatible<br/>(LLM_PROVIDER)<br/>interprets only"]]
    A -- "MCP /mcp<br/>(internal only)" --> M["mfs<br/>Go :8080<br/>MCP server"]
    M --> D[("SQLite ledger<br/>mfs-data volume")]
```
- The browser and the phone app only talk to `assistant`. `mfs` is not reachable from outside Docker.
- The LLM **never** sees or calls MFS tools. It only picks from 8 safe chat tools. The assistant runs them and calls `mfs` itself.
- Money lives only in `mfs` (integer poisha). Chat state lives in the `assistant` LangGraph checkpointer (in memory) and is lost on restart.

### Send money, step by step
```mermaid
sequenceDiagram
    autonumber
    actor U as Customer
    participant W as Web app<br/>(Next.js)
    participant A as AI assistant<br/>(Python, FastAPI + LangGraph)
    participant L as LLM provider
    participant M as MFS ledger<br/>(Go, MCP server)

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

---

[![M8ven Score](https://m8ven.ai/badge/mcp/sayeed1999-mfs-next-aec77z?v=3c2b7d9863fbfc7cea8aebc0d0703528)](https://m8ven.ai/mcp/sayeed1999-mfs-next-aec77z?s=readme)
