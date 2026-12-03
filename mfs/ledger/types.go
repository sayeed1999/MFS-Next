// Package ledger holds the MFS demo ledger logic: reads, number rules, and (T-07) money moves.
// It returns plain Go values shaped like contracts/api.md, MFS MCP tools.
package ledger

import "fmt"

// Error codes from contracts/api.md, MFS MCP tools.
const (
	CodeValidation       = "VALIDATION_ERROR"
	CodeCustomerNotFound = "CUSTOMER_NOT_FOUND"
	CodeInternal         = "INTERNAL_ERROR"
	CodeAmountOutOfRange = "AMOUNT_OUT_OF_RANGE"
	CodePinIncorrect     = "PIN_INCORRECT"
	CodeInsufficient     = "INSUFFICIENT_BALANCE"
	CodeReceiverNotFound = "RECEIVER_NOT_FOUND"
	CodeSelfTransfer     = "SELF_TRANSFER"
	CodeAgentNotFound    = "AGENT_NOT_FOUND"
	CodeNotAnAgent       = "NOT_AN_AGENT"
	CodeInvalidPhone     = "INVALID_PHONE"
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

// Quote is the quote data.
type Quote struct {
	FeePoisha          int64 `json:"fee_poisha"`
	TotalPoisha        int64 `json:"total_poisha"`
	BalancePoisha      int64 `json:"balance_poisha"`
	BalanceAfterPoisha int64 `json:"balance_after_poisha"`
	Sufficient         bool  `json:"sufficient"`
}

// ExecuteRequest is the execute_transaction args.
type ExecuteRequest struct {
	CustomerID         string
	Action             string
	AmountPoisha       int64
	CounterpartyNumber string
	Pin                string
	IdempotencyKey     string
	AutoApproved       bool
}

// Step statuses and labels (contracts/api.md, processing card).
const (
	StepDone   = "done"
	StepFailed = "failed"

	StepVerifyingPin = "Verifying PIN"
	StepProcessing   = "Processing payment"
	StepProcessed    = "Payment processed"
)

// Step is one processing step.
type Step struct {
	Label  string `json:"label"`
	Status string `json:"status"`
}

// Counterparty is the receipt counterparty.
type Counterparty struct {
	Name     *string `json:"name"`
	Number   string  `json:"number"`
	Operator *string `json:"operator"`
}

// Receipt is the fields of the receipt card.
type Receipt struct {
	TransactionCode    string       `json:"transaction_code"`
	Action             string       `json:"action"`
	Counterparty       Counterparty `json:"counterparty"`
	AmountPoisha       int64        `json:"amount_poisha"`
	FeePoisha          int64        `json:"fee_poisha"`
	BalanceAfterPoisha int64        `json:"balance_after_poisha"`
	CreatedAt          string       `json:"created_at"`
	AutoApproved       bool         `json:"auto_approved"`
}

// Execution is the execute_transaction data.
type Execution struct {
	Steps   []Step  `json:"steps"`
	Receipt Receipt `json:"receipt"`
}

// ResetResult is the reset_demo data.
type ResetResult struct {
	Status string `json:"status"`
}
