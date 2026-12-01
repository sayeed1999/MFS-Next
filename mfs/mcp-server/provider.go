// Package mcpserver serves the MFS MCP tools over streamable HTTP (contracts/api.md, MFS MCP tools).
// It imports nothing from the mfs service: the caller passes a ToolProvider.
package mcpserver

import (
	"context"
	"encoding/json"
)

// Error is a tool failure in the contract error shape.
type Error struct {
	Code    string `json:"code"`
	Message string `json:"message"`
	Details []any  `json:"details"`
}

// Result is the outcome of one tool call: Data on success, Err on failure.
type Result struct {
	Data any
	Err  *Error
}

// ToolProvider runs the tools. ListTools names the tools it serves; only names in
// the catalog of this package are registered. CallTool receives the raw JSON args.
type ToolProvider interface {
	ListTools() []string
	CallTool(ctx context.Context, name string, args json.RawMessage) Result
}

// envelope is the JSON structured content of every tool result.
type envelope struct {
	OK    bool   `json:"ok"`
	Data  any    `json:"data,omitempty"`
	Error *Error `json:"error,omitempty"`
}
