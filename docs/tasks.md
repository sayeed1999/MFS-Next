# Tasks
- T-01 MFS foundation + schema and seed | database-engineer | Depends on: - | built
- T-02 MFS foundation + MCP server and read tools | backend-engineer | Depends on: T-01 | built
- T-03 Assistant foundation + MCP client | backend-engineer | Depends on: T-02 | built
- T-04 AI foundation + tool loop and guardrails (direct loop; refactored by T-18) | ai-engineer | Depends on: T-03 | built
- T-05 Foundation + web | frontend-engineer | Depends on: - | built
- T-06 Compose | devops-engineer | Depends on: T-01, T-02, T-03, T-04, T-05 | blocked
- T-07 MFS money tools: quote, execute, settings, reset | backend-engineer | Depends on: T-02 | todo
- T-08 Assistant customers, settings and reset API | backend-engineer | Depends on: T-07, T-18 | todo
- T-09 AI action graph nodes: slot filling, validation, switching, confirmation interrupt | ai-engineer | Depends on: T-07, T-18 | todo
- T-10 AI PIN interrupt, execute node and auto-approve | ai-engineer | Depends on: T-09 | todo
- T-11 Assistant conversations API | backend-engineer | Depends on: T-18 | todo
- T-12 Web customer picker, settings and consent | frontend-engineer | Depends on: T-05 | todo
- T-13 Web chat shell, welcome, balance, history, help | frontend-engineer | Depends on: T-05 | todo
- T-14 Web send money collection and confirm | frontend-engineer | Depends on: T-13 | todo
- T-15 Web cash out and recharge | frontend-engineer | Depends on: T-14 | todo
- T-16 Web PIN, processing and receipt | frontend-engineer | Depends on: T-14 | todo
- T-17 AI provider abstraction: get_ai_client for Anthropic and OpenRouter | ai-engineer | Depends on: T-04 | in-progress
- T-18 AI graph foundation: LangGraph runtime, state, checkpointer, interpret node | ai-engineer | Depends on: T-04, T-17 | todo

## Run order
Status vocabulary: `built` is set by the owner; `done` only by qa-tester. T-01, T-02, T-03 stay `built`.
1. T-01, T-02, T-03: built.
2. Parallel batch A: T-04 (ai-engineer, writes `assistant/ai/`) and T-05 (frontend-engineer, writes `web/`). No dependency edge and no shared files.
3. T-06 Compose (needs T-04 and T-05 built).
4. After T-04: T-11 (backend). After T-05: T-12, T-13 (frontend). T-07 (backend, needs T-02 only) can run any time after T-02, in parallel with batch A (it writes `mfs/`).
5. Then T-08, T-09, T-10, T-14, T-15, T-16 by dependency.
6. T-17 (added 2026-12-02, user request: no vendor lock) runs next for ai-engineer: it reworks `ai/llm`, `ai/loop.py`, `ai/tools.py`, so T-09 and T-11 wait for it. It does not touch `mfs/` or `web/`, so T-07, T-12, T-13 may run in parallel.
7. T-18 (added 2026-12-02, user decision: AI runtime `langgraph`) runs right after T-17 (both rewrite `ai/loop.py` and `ai/service.py`, so never in parallel). It refactors the built T-04 engine onto a LangGraph graph with stub nodes; T-04 stays `built` and its Acceptance is re-run inside T-18.
8. After T-18: T-09 (needs T-07 too), then T-10; T-11 and T-08 (backend, `assistant/conversations/` and `assistant/customers/`; both need the T-18 `ChatEngine`) run in parallel with T-09. T-09 and T-10 write `assistant/ai/graph/` only; T-11 and T-08 do not touch it.
9. Order: T-17 -> T-18 -> T-09 -> T-10. T-06 is blocked on Docker and independent of this chain (its compose file does not change for LangGraph).
