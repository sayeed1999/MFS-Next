# mfs

Go service: the demo ledger (SQLite) and the MCP server (`/mcp`) the assistant calls. No real money.
See `docs/architecture.md` sections 3, 4 and 11 and `contracts/api.md`, MFS MCP tools.

Run from this folder: `go run . migrate`, `go run . seed`, `go run . serve`.

Tools: `sqlc generate` regenerates `gen/` from `queries/` and `migrations/`. Tests: `go test -race ./...`. Lint: `golangci-lint run` and `gofmt -l .`.

## Decisions (T-02, prototype)
- `/mcp` is stateless streamable HTTP with JSON responses: no MCP session to lose when `mfs` restarts; one presenter needs no server push.
- Tool names and input schemas live in `mcp-server/tools.go`; `main` supplies a `ToolProvider` (`tools.go`) that calls `ledger`. Unknown tool names are an MCP protocol error from the SDK.
- Tool args are decoded strictly: unknown fields, wrong types, or missing required args return `VALIDATION_ERROR`.
- Times are returned as RFC 3339 seconds with a fixed `+06:00` offset (Asia/Dhaka has no DST), so the image needs no tzdata.
- `find_accounts` on an invalid number returns `operator: null` and no lookup.
- Unexpected DB failures return tool error `INTERNAL_ERROR` (logged at error level).
