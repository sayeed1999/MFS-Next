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

		"quote":               t.quote,
		"execute_transaction": t.executeTransaction,
		"set_auto_approve":    t.setAutoApprove,
		"reset_demo":          t.resetDemo,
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

type quoteArgs struct {
	CustomerID   *string `json:"customer_id"`
	Action       *string `json:"action"`
	AmountPoisha *int64  `json:"amount_poisha"`
}

type executeArgs struct {
	CustomerID         *string `json:"customer_id"`
	Action             *string `json:"action"`
	AmountPoisha       *int64  `json:"amount_poisha"`
	CounterpartyNumber *string `json:"counterparty_number"`
	Pin                *string `json:"pin"`
	IdempotencyKey     *string `json:"idempotency_key"`
	AutoApproved       *bool   `json:"auto_approved"`
}

type autoApproveArgs struct {
	CustomerID *string `json:"customer_id"`
	Action     *string `json:"action"`
	Enabled    *bool   `json:"enabled"`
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

func (t *ledgerTools) quote(ctx context.Context, raw json.RawMessage) mcpserver.Result {
	var a quoteArgs
	if r, ok := decode(raw, &a); !ok {
		return r
	}
	if a.CustomerID == nil || a.Action == nil || a.AmountPoisha == nil {
		return invalid("customer_id, action and amount_poisha are required.")
	}
	return respond(t.svc.Quote(ctx, *a.CustomerID, *a.Action, *a.AmountPoisha))
}

func (t *ledgerTools) executeTransaction(ctx context.Context, raw json.RawMessage) mcpserver.Result {
	var a executeArgs
	if r, ok := decode(raw, &a); !ok {
		return r
	}
	if a.CustomerID == nil || a.Action == nil || a.AmountPoisha == nil || a.CounterpartyNumber == nil ||
		a.Pin == nil || a.IdempotencyKey == nil || a.AutoApproved == nil {
		return invalid("customer_id, action, amount_poisha, counterparty_number, pin, idempotency_key and auto_approved are required.")
	}
	return respond(t.svc.Execute(ctx, ledger.ExecuteRequest{
		CustomerID:         *a.CustomerID,
		Action:             *a.Action,
		AmountPoisha:       *a.AmountPoisha,
		CounterpartyNumber: *a.CounterpartyNumber,
		Pin:                *a.Pin,
		IdempotencyKey:     *a.IdempotencyKey,
		AutoApproved:       *a.AutoApproved,
	}))
}

func (t *ledgerTools) setAutoApprove(ctx context.Context, raw json.RawMessage) mcpserver.Result {
	var a autoApproveArgs
	if r, ok := decode(raw, &a); !ok {
		return r
	}
	if a.CustomerID == nil || a.Action == nil || a.Enabled == nil {
		return invalid("customer_id, action and enabled are required.")
	}
	return respond(t.svc.SetAutoApprove(ctx, *a.CustomerID, *a.Action, *a.Enabled))
}

func (t *ledgerTools) resetDemo(ctx context.Context, raw json.RawMessage) mcpserver.Result {
	var a struct{}
	if r, ok := decode(raw, &a); !ok {
		return r
	}
	return respond(t.svc.Reset(ctx))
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
