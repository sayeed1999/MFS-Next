package main

import (
	"bytes"
	"context"
	"encoding/json"

	"github.com/sayeed1999/mfs-next/mfs/ledger"
	mcpserver "github.com/sayeed1999/mfs-next/mfs/mcp-server"
)

// ledgerTools is the mcpserver.ToolProvider backed by the ledger.
type ledgerTools struct {
	svc      *ledger.Service
	handlers map[string]func(context.Context, json.RawMessage) mcpserver.Result
}

func newLedgerTools(svc *ledger.Service) *ledgerTools {
	t := &ledgerTools{svc: svc}
	t.handlers = map[string]func(context.Context, json.RawMessage) mcpserver.Result{
		"list_accounts":    t.listAccounts,
		"get_customer":     t.getCustomer,
		"find_accounts":    t.findAccounts,
		"get_transactions": t.getTransactions,
		"get_settings":     t.getSettings,
	}
	return t
}

func (t *ledgerTools) ListTools() []string {
	names := make([]string, 0, len(t.handlers))
	for name := range t.handlers {
		names = append(names, name)
	}
	return names
}

func (t *ledgerTools) CallTool(ctx context.Context, name string, args json.RawMessage) mcpserver.Result {
	h, ok := t.handlers[name]
	if !ok {
		return failure(&ledger.Error{Code: "TOOL_NOT_ALLOWED", Message: "Unknown tool.", Details: []any{}})
	}
	return h(ctx, args)
}

type customerArgs struct {
	CustomerID *string `json:"customer_id"`
}

type findArgs struct {
	Query *string `json:"query"`
}

type transactionsArgs struct {
	CustomerID *string `json:"customer_id"`
	Limit      *int    `json:"limit"`
}

func (t *ledgerTools) listAccounts(ctx context.Context, raw json.RawMessage) mcpserver.Result {
	var a struct{}
	if r, ok := decode(raw, &a); !ok {
		return r
	}
	return respond(t.svc.ListAccounts(ctx))
}

func (t *ledgerTools) getCustomer(ctx context.Context, raw json.RawMessage) mcpserver.Result {
	var a customerArgs
	if r, ok := decode(raw, &a); !ok {
		return r
	}
	if a.CustomerID == nil {
		return invalid("customer_id is required.")
	}
	return respond(t.svc.GetCustomer(ctx, *a.CustomerID))
}

func (t *ledgerTools) findAccounts(ctx context.Context, raw json.RawMessage) mcpserver.Result {
	var a findArgs
	if r, ok := decode(raw, &a); !ok {
		return r
	}
	if a.Query == nil {
		return invalid("query is required.")
	}
	return respond(t.svc.FindAccounts(ctx, *a.Query))
}

func (t *ledgerTools) getTransactions(ctx context.Context, raw json.RawMessage) mcpserver.Result {
	var a transactionsArgs
	if r, ok := decode(raw, &a); !ok {
		return r
	}
	if a.CustomerID == nil || a.Limit == nil {
		return invalid("customer_id and limit are required.")
	}
	return respond(t.svc.GetTransactions(ctx, *a.CustomerID, *a.Limit))
}

func (t *ledgerTools) getSettings(ctx context.Context, raw json.RawMessage) mcpserver.Result {
	var a customerArgs
	if r, ok := decode(raw, &a); !ok {
		return r
	}
	if a.CustomerID == nil {
		return invalid("customer_id is required.")
	}
	return respond(t.svc.GetSettings(ctx, *a.CustomerID))
}

// decode parses args strictly: unknown fields or wrong types are VALIDATION_ERROR.
func decode(raw json.RawMessage, dst any) (mcpserver.Result, bool) {
	dec := json.NewDecoder(bytes.NewReader(raw))
	dec.DisallowUnknownFields()
	if err := dec.Decode(dst); err != nil {
		return invalid("Arguments do not match the tool schema."), false
	}
	if dec.More() {
		return invalid("Arguments do not match the tool schema."), false
	}
	return mcpserver.Result{}, true
}

func invalid(msg string) mcpserver.Result {
	return failure(&ledger.Error{Code: ledger.CodeValidation, Message: msg, Details: []any{}})
}

func respond[T any](data T, err *ledger.Error) mcpserver.Result {
	if err != nil {
		return failure(err)
	}
	return mcpserver.Result{Data: data}
}

func failure(e *ledger.Error) mcpserver.Result {
	details := e.Details
	if details == nil {
		details = []any{}
	}
	return mcpserver.Result{Err: &mcpserver.Error{Code: e.Code, Message: e.Message, Details: details}}
}
