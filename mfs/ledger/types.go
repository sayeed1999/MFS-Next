// Package ledger holds the MFS demo ledger logic: reads, number rules, and (T-07) money moves.
// It returns plain Go values shaped like contracts/api.md, MFS MCP tools.
package ledger

import "fmt"

// Error codes from contracts/api.md, MFS MCP tools.
const (
	CodeValidation       = "VALIDATION_ERROR"
	CodeCustomerNotFound = "CUSTOMER_NOT_FOUND"
	CodeInternal         = "INTERNAL_ERROR"
)

// Error is a contract error: code, human message, details.
type Error struct {
	Code    string
	Message string
	Details []any
}

func (e *Error) Error() string { return fmt.Sprintf("%s: %s", e.Code, e.Message) }

func validationError(msg string) *Error {
	return &Error{Code: CodeValidation, Message: msg, Details: []any{}}
}

func customerNotFound() *Error {
	return &Error{Code: CodeCustomerNotFound, Message: "No customer with that id.", Details: []any{}}
}

// CustomerWithPin is a list_accounts customer.
type CustomerWithPin struct {
	ID            string `json:"id"`
	Name          string `json:"name"`
	Number        string `json:"number"`
	BalancePoisha int64  `json:"balance_poisha"`
	DemoPin       string `json:"demo_pin"`
}

// Agent is a list_accounts agent.
type Agent struct {
	ID     string `json:"id"`
	Name   string `json:"name"`
	Number string `json:"number"`
}

// Accounts is the list_accounts data.
type Accounts struct {
	Customers []CustomerWithPin `json:"customers"`
	Agents    []Agent           `json:"agents"`
}

// Customer is the get_customer data.
type Customer struct {
	ID            string `json:"id"`
	Name          string `json:"name"`
	Number        string `json:"number"`
	BalancePoisha int64  `json:"balance_poisha"`
}

// Match is one find_accounts match.
type Match struct {
	ID     string `json:"id"`
	Name   string `json:"name"`
	Number string `json:"number"`
	Type   string `json:"type"`
}

// FindResult is the find_accounts data.
type FindResult struct {
	Kind        string  `json:"kind"`
	NumberValid bool    `json:"number_valid"`
	Operator    *string `json:"operator"`
	Matches     []Match `json:"matches"`
}

// TransactionItem is the contract Transaction item.
type TransactionItem struct {
	TransactionCode    string  `json:"transaction_code"`
	Kind               string  `json:"kind"`
	Direction          string  `json:"direction"`
	CounterpartyName   *string `json:"counterparty_name"`
	CounterpartyNumber string  `json:"counterparty_number"`
	Operator           *string `json:"operator"`
	AmountPoisha       int64   `json:"amount_poisha"`
	FeePoisha          int64   `json:"fee_poisha"`
	AutoApproved       bool    `json:"auto_approved"`
	CreatedAt          string  `json:"created_at"`
}

// Transactions is the get_transactions data.
type Transactions struct {
	Items []TransactionItem `json:"items"`
}

// AutoApprove is the per-action auto-approve flags.
type AutoApprove struct {
	SendMoney      bool `json:"send_money"`
	CashOut        bool `json:"cash_out"`
	MobileRecharge bool `json:"mobile_recharge"`
}

// Settings is the contract Settings shape.
type Settings struct {
	AutoApprove AutoApprove `json:"auto_approve"`
}
