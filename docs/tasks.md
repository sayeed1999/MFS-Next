# Tasks
- T-01 MFS foundation + schema and seed | database-engineer | Depends on: - | built
- T-02 MFS foundation + MCP server and read tools | backend-engineer | Depends on: T-01 | built
- T-03 Assistant foundation + MCP client | backend-engineer | Depends on: T-02 | built
- T-04 AI foundation + tool loop and guardrails (direct loop; refactored by T-18) | ai-engineer | Depends on: T-03 | built
- T-05 Foundation + web | frontend-engineer | Depends on: - | built
- T-06 Compose (docker or podman) | devops-engineer | Depends on: T-01, T-02, T-03, T-04, T-05, T-18 | built
- T-07 MFS money tools: quote, execute, settings, reset | backend-engineer | Depends on: T-02 | built
- T-08 Assistant customers, settings and reset API | backend-engineer | Depends on: T-07, T-18 | built
- T-09 AI action graph nodes: slot filling, validation, switching, confirmation interrupt | ai-engineer | Depends on: T-07, T-18 | built
- T-10 AI PIN interrupt, execute node and auto-approve | ai-engineer | Depends on: T-09 | built
- T-11 Assistant conversations API | backend-engineer | Depends on: T-18 | built
- T-12 Web customer picker, settings and consent | frontend-engineer | Depends on: T-05 | built
- T-13 Web chat shell, welcome, balance, history, help | frontend-engineer | Depends on: T-05 | built
- T-14 Web send money collection and confirm | frontend-engineer | Depends on: T-13 | built
- T-15 Web cash out and recharge | frontend-engineer | Depends on: T-14 | built
- T-16 Web PIN, processing and receipt | frontend-engineer | Depends on: T-14 | built
- T-17 AI provider abstraction: get_ai_client for Anthropic and OpenRouter | ai-engineer | Depends on: T-04 | built
- T-18 AI graph foundation: LangGraph runtime, state, checkpointer, interpret node | ai-engineer | Depends on: T-04, T-17 | built
- T-19 AI confirmation consent and Change amount (H-001) | ai-engineer | Depends on: T-10 | built
- T-20 OpenRouter default openrouter/free and round-1 retry on a call-less answer | ai-engineer | Depends on: T-19 | built
- T-21 Foundation + mobile | frontend-engineer | Depends on: - | blocked
- T-22 Mobile customer picker, settings and consent | frontend-engineer | Depends on: T-21 | built (on-device checks pending an Android emulator)
- T-23 Mobile chat shell, welcome, balance, history, help | frontend-engineer | Depends on: T-21 | built (on-device checks pending an Android emulator)
- T-24 Mobile send money collection and confirm | frontend-engineer | Depends on: T-23 | built (on-device checks pending an Android emulator)
- T-25 Mobile cash out and recharge | frontend-engineer | Depends on: T-24 | built (on-device checks pending an Android emulator)
- T-26 Mobile PIN, processing, receipt and safe retry | frontend-engineer | Depends on: T-24 | built (on-device checks pending an Android emulator; live PIN/receipt path not run: AI provider rate-limited)
- T-27 Android APK build and phone check | frontend-engineer | Depends on: T-21, T-22, T-23, T-24, T-25, T-26 | todo

## Run order
Status vocabulary: `built` is set by the owner; `done` only by qa-tester (skipped for now, user 2026-12-03).
Built: T-01, T-02, T-03, T-04, T-05, T-17 (T-17 checked 2026-12-03: `ai/llm/` package, factory, both adapters, config, env templates, compose lines present; ruff clean; 50 passed, 1 skipped (needs live mfs)).
Batches below are run in order. Tasks joined by `||` share no files and run in parallel; `->` runs in one owner session, in order.

- Batch 1: T-18 (ai-engineer: `assistant/ai/`, `assistant/main.py`, `assistant/pyproject.toml`, `uv.lock`) || T-07 (backend-engineer: `mfs/` only) || T-12 -> T-13 (frontend-engineer: `web/` only)
- Batch 2 (needs T-18 and T-07 built): T-06 (devops-engineer: `compose.yaml`, Dockerfiles, `.dockerignore`, root `.env.example`, README run section) || T-09 (ai-engineer: `assistant/ai/graph/`) || T-11 -> T-08 (backend-engineer: `assistant/conversations/`, then `assistant/customers/`; both edit `assistant/main.py`, so never in parallel) || T-14 (frontend-engineer: `web/`)
- Batch 3 (needs T-09 and T-14 built): T-10 (ai-engineer: `assistant/ai/graph/`, `assistant/ai/service.py`) || T-15 -> T-16 (frontend-engineer: `web/`, same chat screens)
- Batch 4 (needs T-10 built): T-19 (ai-engineer: `assistant/ai/graph/`, `assistant/ai/replies.py`, tests). Same files as T-10, so never in parallel with it.
- Batch 5 (needs T-19 built): T-20 (ai-engineer: `assistant/ai/llm/factory.py`, `assistant/ai/graph/nodes_input.py`, tests). Never in parallel with another `assistant/ai/` task.
- After Batch 4: devops-engineer re-runs the T-06 Acceptance with `podman compose up --build -d` as an end-to-end smoke of the finished build (no status change unless it fails; then a handoff to the failing owner).

Why this order: T-18 -> T-09 -> T-10 is the longest chain, so it starts first. T-06 waits for T-18 because its image check needs `langgraph` in `uv.lock`, and building while T-18 rewrites the lock would fail `uv sync --frozen`. T-06 runs while other tasks edit source; if an image build fails on a half-finished file from a parallel task, rebuild once that task is `built` before reporting a defect.
- Batch 6 (R-11 phone app, added 2026-12-05; touches only `mobile/`): T-21 -> T-22 -> T-23 -> T-24 -> T-25 -> T-26 -> T-27, one frontend-engineer session at a time (all edit `mobile/src/components/` and `app/chat.tsx`). Needs the Compose stack running and an Android emulator. No backend, contract, Compose or web change. T-27 needs the user's Expo account login for the EAS build.
