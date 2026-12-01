package mcpserver

import (
	"context"
	"encoding/json"
	"log/slog"
	"net/http"
	"sort"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

// Server name and version reported to MCP clients.
const (
	serverName    = "mfs"
	serverVersion = "0.1.0"
)

// NewServer builds an MCP server with the provider's tools that are in the catalog.
func NewServer(p ToolProvider, log *slog.Logger) *mcp.Server {
	s := mcp.NewServer(&mcp.Implementation{Name: serverName, Version: serverVersion}, nil)
	names := p.ListTools()
	sort.Strings(names)
	for _, name := range names {
		def, ok := catalog[name]
		if !ok {
			log.Warn("mcp tool not in catalog, skipped", "tool", name)
			continue
		}
		s.AddTool(&mcp.Tool{Name: name, Description: def.description, InputSchema: def.inputSchema}, toolHandler(p, name, log))
	}
	return s
}

// NewHandler returns the streamable HTTP handler to mount at /mcp.
// Stateless: every request stands alone, so an mfs restart never breaks a client session.
func NewHandler(p ToolProvider, log *slog.Logger) http.Handler {
	s := NewServer(p, log)
	return mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return s },
		&mcp.StreamableHTTPOptions{Stateless: true, JSONResponse: true})
}

func toolHandler(p ToolProvider, name string, log *slog.Logger) mcp.ToolHandler {
	return func(ctx context.Context, req *mcp.CallToolRequest) (*mcp.CallToolResult, error) {
		args := req.Params.Arguments
		if len(args) == 0 {
			args = json.RawMessage(`{}`)
		}
		res := p.CallTool(ctx, name, args)
		env := envelope{OK: res.Err == nil, Data: res.Data, Error: res.Err}
		if res.Err != nil {
			env.Data = nil
			if res.Err.Details == nil {
				res.Err.Details = []any{}
			}
			log.WarnContext(ctx, "mcp tool failed", "tool", name, "code", res.Err.Code)
		}
		body, err := json.Marshal(env)
		if err != nil {
			return nil, err
		}
		return &mcp.CallToolResult{
			Content:           []mcp.Content{&mcp.TextContent{Text: string(body)}},
			StructuredContent: json.RawMessage(body),
			IsError:           res.Err != nil,
		}, nil
	}
}
