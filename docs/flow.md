# Flow
- Stage: MVP
- Designed: R-01, R-02, R-03, R-04, R-05, R-06, R-07, R-08, R-09, R-10
- Open handoffs: -
- QA: none
- Ship: none

## Decisions made on the user's behalf
(User instruction 2026-12-02: "for clarifications, choose the most appropriate one for prototyping i will review at last.")
- T-01 (database-engineer): prototype decisions D1-D8 recorded in docs/schema.md (UTC text timestamps, case-insensitive unique names, limits/fees enforced in DB, fixed seed UUIDs, etc.).

## Log
- T-01 built (database-engineer).
- T-02 built (backend-engineer). Decisions in mfs/README.md (stateless streamable HTTP /mcp, strict arg validation, +06:00 timestamps).
- T-03 built (backend-engineer). Decisions in assistant/README.md (CORS_ORIGINS accepts comma list, no retry on timeouts, httpx2 dep).
