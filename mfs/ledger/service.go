package ledger

import (
	"context"
	"crypto/rand"
	"crypto/subtle"
	"database/sql"
	"errors"
	"log/slog"
	"math/big"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/google/uuid"

	"github.com/sayeed1999/mfs-next/mfs/gen"
	"github.com/sayeed1999/mfs-next/mfs/seed"
)

// dbTimeout bounds every database call; resetTimeout bounds the wipe and re-seed.
const (
	dbTimeout    = 3 * time.Second
	resetTimeout = 10 * time.Second
)

// Limits from contracts/api.md.
const (
	maxQueryLen        = 60
	minTransactionsReq = 1
	maxTransactionsReq = 10
	// maxIdempotencyKeyLen is the schema limit (transactions_idempotency_key_length_check).
	maxIdempotencyKeyLen = 64
)

// dhaka is Asia/Dhaka (UTC+6, no DST); fixed so the binary needs no tzdata.
var dhaka = time.FixedZone("Asia/Dhaka", 6*60*60)

const storedTimeLayout = "2006-01-02T15:04:05.000Z"

// Service is the ledger. It owns the database handle and logger.
type Service struct {
	db  *sql.DB
	q   *gen.Queries
	log *slog.Logger
}

// NewService builds the ledger over an open database.
func NewService(db *sql.DB, log *slog.Logger) *Service {
	return &Service{db: db, q: gen.New(db), log: log}
}

func withTimeout(ctx context.Context) (context.Context, context.CancelFunc) {
	return context.WithTimeout(ctx, dbTimeout)
}

func (s *Service) internal(ctx context.Context, op string, err error) *Error {
	s.log.ErrorContext(ctx, "ledger query failed", "op", op, "error", err)
	return &Error{Code: CodeInternal, Message: "The ledger could not answer.", Details: []any{}}
}

// ListAccounts returns every customer (with demo PIN) and agent, ordered by name.
func (s *Service) ListAccounts(ctx context.Context) (Accounts, *Error) {
	ctx, cancel := withTimeout(ctx)
	defer cancel()
	rows, err := s.q.ListAccounts(ctx)
	if err != nil {
		return Accounts{}, s.internal(ctx, "list_accounts", err)
	}
	out := Accounts{Customers: []CustomerWithPin{}, Agents: []Agent{}}
	for _, r := range rows {
		if r.Type == "agent" {
			out.Agents = append(out.Agents, Agent{ID: r.ID, Name: r.Name, Number: r.Number})
			continue
		}
		out.Customers = append(out.Customers, CustomerWithPin{
			ID: r.ID, Name: r.Name, Number: r.Number, BalancePoisha: r.BalancePoisha, DemoPin: r.DemoPin.String,
		})
	}
	return out, nil
}

// GetCustomer returns one customer, or CUSTOMER_NOT_FOUND.
func (s *Service) GetCustomer(ctx context.Context, customerID string) (Customer, *Error) {
	if strings.TrimSpace(customerID) == "" {
		return Customer{}, validationError("customer_id is required.")
	}
	ctx, cancel := withTimeout(ctx)
	defer cancel()
	r, err := s.q.GetCustomer(ctx, customerID)
	if errors.Is(err, sql.ErrNoRows) {
		return Customer{}, customerNotFound()
	}
	if err != nil {
		return Customer{}, s.internal(ctx, "get_customer", err)
	}
	return Customer{ID: r.ID, Name: r.Name, Number: r.Number, BalancePoisha: r.BalancePoisha}, nil
}

// FindAccounts looks up accounts by number or by name (contracts/api.md, find_accounts).
func (s *Service) FindAccounts(ctx context.Context, query string) (FindResult, *Error) {
	query = strings.TrimSpace(query)
	if query == "" || utf8.RuneCountInString(query) > maxQueryLen {
		return FindResult{}, validationError("query must be 1 to 60 characters.")
	}
	ctx, cancel := withTimeout(ctx)
	defer cancel()

	if number, digits := NormalizeNumber(query); digits {
		res := FindResult{Kind: "number", NumberValid: ValidNumber(number), Matches: []Match{}}
		if !res.NumberValid {
			return res, nil
		}
		if op, ok := OperatorFor(number); ok {
			res.Operator = &op
		}
		r, err := s.q.GetAccountByNumber(ctx, number)
		if errors.Is(err, sql.ErrNoRows) {
			return res, nil
		}
		if err != nil {
			return FindResult{}, s.internal(ctx, "find_accounts", err)
		}
		res.Matches = append(res.Matches, Match{ID: r.ID, Name: r.Name, Number: r.Number, Type: r.Type})
		return res, nil
	}

	rows, err := s.q.ListAccounts(ctx)
	if err != nil {
		return FindResult{}, s.internal(ctx, "find_accounts", err)
	}
	res := FindResult{Kind: "name", NumberValid: true, Matches: []Match{}}
	for _, r := range rows {
		if nameMatches(r.Name, query) {
			res.Matches = append(res.Matches, Match{ID: r.ID, Name: r.Name, Number: r.Number, Type: r.Type})
		}
	}
	return res, nil
}

// GetTransactions returns the customer's newest transactions, limit 1 to 10.
func (s *Service) GetTransactions(ctx context.Context, customerID string, limit int) (Transactions, *Error) {
	if limit < minTransactionsReq || limit > maxTransactionsReq {
		return Transactions{}, validationError("limit must be 1 to 10.")
	}
	if _, e := s.GetCustomer(ctx, customerID); e != nil {
		return Transactions{}, e
	}
	ctx, cancel := withTimeout(ctx)
	defer cancel()
	rows, err := s.q.ListTransactionsForAccount(ctx, gen.ListTransactionsForAccountParams{
		AccountID: customerID, RowLimit: int64(limit),
	})
	if err != nil {
		return Transactions{}, s.internal(ctx, "get_transactions", err)
	}
	out := Transactions{Items: make([]TransactionItem, 0, len(rows))}
	for _, r := range rows {
		item := TransactionItem{
			TransactionCode: r.Code,
			Kind:            r.Kind,
			Operator:        nullable(r.Operator),
			AmountPoisha:    r.AmountPoisha,
			FeePoisha:       r.FeePoisha,
			AutoApproved:    r.AutoApproved == 1,
			CreatedAt:       toDhaka(r.CreatedAt),
		}
		if r.AccountID == customerID {
			item.Direction = "out"
			item.CounterpartyName = nullable(r.CounterpartyName)
			item.CounterpartyNumber = r.CounterpartyNumber
		} else {
			item.Direction = "in"
			name := r.PayerName
			item.CounterpartyName = &name
			item.CounterpartyNumber = r.PayerNumber
		}
		out.Items = append(out.Items, item)
	}
	return out, nil
}

// GetSettings returns the customer's auto-approve flags; a missing row is off.
func (s *Service) GetSettings(ctx context.Context, customerID string) (Settings, *Error) {
	if _, e := s.GetCustomer(ctx, customerID); e != nil {
		return Settings{}, e
	}
	ctx, cancel := withTimeout(ctx)
	defer cancel()
	rows, err := s.q.ListAutoApproveSettings(ctx, customerID)
	if err != nil {
		return Settings{}, s.internal(ctx, "get_settings", err)
	}
	var out Settings
	for _, r := range rows {
		on := r.Enabled == 1
		switch r.Action {
		case "send_money":
			out.AutoApprove.SendMoney = on
		case "cash_out":
			out.AutoApprove.CashOut = on
		case "mobile_recharge":
			out.AutoApprove.MobileRecharge = on
		}
	}
	return out, nil
}

func nullable(v sql.NullString) *string {
	if !v.Valid {
		return nil
	}
	s := v.String
	return &s
}

// toDhaka converts a stored UTC timestamp to ISO-8601 with the Asia/Dhaka offset.
func toDhaka(stored string) string {
	t, err := time.Parse(storedTimeLayout, stored)
	if err != nil {
		t, err = time.Parse(time.RFC3339Nano, stored)
		if err != nil {
			return stored
		}
	}
	return t.In(dhaka).Format(time.RFC3339)
}

// Quote prices an action for a customer: fee, total, and the balance after (contracts/api.md, quote).
func (s *Service) Quote(ctx context.Context, customerID, action string, amountPoisha int64) (Quote, *Error) {
	if _, ok := LimitFor(action); !ok {
		return Quote{}, validationError("action must be send_money, cash_out or mobile_recharge.")
	}
	c, e := s.GetCustomer(ctx, customerID)
	if e != nil {
		return Quote{}, e
	}
	if e := checkAmount(action, amountPoisha); e != nil {
		return Quote{}, e
	}
	fee := Fee(action, amountPoisha)
	total := amountPoisha + fee
	return Quote{
		FeePoisha:          fee,
		TotalPoisha:        total,
		BalancePoisha:      c.BalancePoisha,
		BalanceAfterPoisha: c.BalancePoisha - total,
		Sufficient:         c.BalancePoisha >= total,
	}, nil
}

// SetAutoApprove turns auto-approve on or off for one action and returns the settings.
func (s *Service) SetAutoApprove(ctx context.Context, customerID, action string, enabled bool) (Settings, *Error) {
	if _, ok := LimitFor(action); !ok {
		return Settings{}, validationError("action must be send_money, cash_out or mobile_recharge.")
	}
	if _, e := s.GetCustomer(ctx, customerID); e != nil {
		return Settings{}, e
	}
	id, err := uuid.NewV7()
	if err != nil {
		return Settings{}, s.internal(ctx, "set_auto_approve", err)
	}
	now := nowStored()
	wctx, cancel := withTimeout(ctx)
	err = s.q.UpsertAutoApproveSetting(wctx, gen.UpsertAutoApproveSettingParams{
		ID: id.String(), AccountID: customerID, Action: action, Enabled: boolInt(enabled), CreatedAt: now, UpdatedAt: now,
	})
	cancel()
	if err != nil {
		return Settings{}, s.internal(ctx, "set_auto_approve", err)
	}
	return s.GetSettings(ctx, customerID)
}

// Reset wipes the ledger and re-runs the demo seed in one transaction (R-01).
func (s *Service) Reset(ctx context.Context) (ResetResult, *Error) {
	ctx, cancel := context.WithTimeout(ctx, resetTimeout)
	defer cancel()
	if err := seed.Reset(ctx, s.db); err != nil {
		return ResetResult{}, s.internal(ctx, "reset_demo", err)
	}
	s.log.InfoContext(ctx, "demo reset", "request_id", requestIDFrom(ctx))
	return ResetResult{Status: "reset"}, nil
}

// Execute moves demo money once per idempotency key, in one SQLite transaction
// (contracts/api.md, execute_transaction). Any error rolls back; nothing moves.
func (s *Service) Execute(ctx context.Context, req ExecuteRequest) (Execution, *Error) {
	if _, ok := LimitFor(req.Action); !ok {
		return Execution{}, validationError("action must be send_money, cash_out or mobile_recharge.")
	}
	if strings.TrimSpace(req.CustomerID) == "" {
		return Execution{}, validationError("customer_id is required.")
	}
	if _, err := uuid.Parse(req.IdempotencyKey); err != nil || len(req.IdempotencyKey) > maxIdempotencyKeyLen {
		return Execution{}, validationError("idempotency_key must be a UUID.")
	}
	code, err := newCode()
	if err != nil {
		return Execution{}, s.internal(ctx, "execute_transaction", err)
	}
	log := s.log.With("transaction_code", code, "request_id", requestIDFrom(ctx))

	ctx, cancel := withTimeout(ctx)
	defer cancel()
	tx, err := s.db.BeginTx(ctx, nil)
	if err != nil {
		return Execution{}, s.internal(ctx, "execute_transaction", err)
	}
	defer func() { _ = tx.Rollback() }()
	q := s.q.WithTx(tx)

	if prior, found, e := s.storedExecution(ctx, q, req.IdempotencyKey); e != nil || found {
		if found {
			log.InfoContext(ctx, "idempotent replay", "stored_code", prior.Receipt.TransactionCode)
		}
		return prior, e
	}

	log.InfoContext(ctx, StepVerifyingPin)
	payer, err := q.GetAccount(ctx, req.CustomerID)
	if errors.Is(err, sql.ErrNoRows) || (err == nil && payer.Type != "customer") {
		return Execution{}, stepError(customerNotFound(), StepVerifyingPin)
	}
	if err != nil {
		return Execution{}, s.internal(ctx, "execute_transaction", err)
	}
	if !payer.DemoPin.Valid || subtle.ConstantTimeCompare([]byte(payer.DemoPin.String), []byte(req.Pin)) != 1 {
		log.InfoContext(ctx, "pin incorrect", "step", StepVerifyingPin)
		return Execution{}, stepError(&Error{Code: CodePinIncorrect, Message: "That PIN is wrong."}, StepVerifyingPin)
	}

	log.InfoContext(ctx, StepProcessing)
	if e := checkAmount(req.Action, req.AmountPoisha); e != nil {
		return Execution{}, stepError(e, StepVerifyingPin, StepProcessing)
	}
	cp, e := s.counterparty(ctx, q, payer.ID, req)
	if e != nil {
		if e.Code == CodeInternal {
			return Execution{}, e
		}
		return Execution{}, stepError(e, StepVerifyingPin, StepProcessing)
	}
	fee := Fee(req.Action, req.AmountPoisha)
	total := req.AmountPoisha + fee
	if payer.BalancePoisha < total {
		return Execution{}, stepError(&Error{
			Code: CodeInsufficient, Message: "The balance is too low for this amount and fee.",
		}, StepVerifyingPin, StepProcessing)
	}

	now := nowStored()
	if err := q.AddToBalance(ctx, gen.AddToBalanceParams{DeltaPoisha: -total, UpdatedAt: now, ID: payer.ID}); err != nil {
		return Execution{}, s.internal(ctx, "execute_transaction", err)
	}
	if cp.accountID != "" {
		if err := q.AddToBalance(ctx, gen.AddToBalanceParams{DeltaPoisha: req.AmountPoisha, UpdatedAt: now, ID: cp.accountID}); err != nil {
			return Execution{}, s.internal(ctx, "execute_transaction", err)
		}
	}
	id, err := uuid.NewV7()
	if err != nil {
		return Execution{}, s.internal(ctx, "execute_transaction", err)
	}
	err = q.InsertTransaction(ctx, gen.InsertTransactionParams{
		ID:                    id.String(),
		Code:                  code,
		Kind:                  req.Action,
		AccountID:             payer.ID,
		CounterpartyAccountID: nullString(cp.accountID),
		CounterpartyNumber:    cp.number,
		Operator:              nullString(cp.operator),
		AmountPoisha:          req.AmountPoisha,
		FeePoisha:             fee,
		BalanceAfterPoisha:    payer.BalancePoisha - total,
		AutoApproved:          boolInt(req.AutoApproved),
		IdempotencyKey:        req.IdempotencyKey,
		CreatedAt:             now,
		UpdatedAt:             now,
	})
	if err != nil && strings.Contains(err.Error(), "transactions.idempotency_key") {
		// A concurrent call with the same key won: return its result, nothing moves here.
		_ = tx.Rollback()
		prior, _, e := s.storedExecution(ctx, s.q, req.IdempotencyKey)
		return prior, e
	}
	if err != nil {
		return Execution{}, s.internal(ctx, "execute_transaction", err)
	}
	if err := tx.Commit(); err != nil {
		return Execution{}, s.internal(ctx, "execute_transaction", err)
	}
	log.InfoContext(ctx, StepProcessed, "action", req.Action, "amount_poisha", req.AmountPoisha, "fee_poisha", fee)

	var name, operator *string
	if cp.name != "" {
		name = &cp.name
	}
	if cp.operator != "" {
		operator = &cp.operator
	}
	return Execution{Steps: doneSteps(), Receipt: Receipt{
		TransactionCode:    code,
		Action:             req.Action,
		Counterparty:       Counterparty{Name: name, Number: cp.number, Operator: operator},
		AmountPoisha:       req.AmountPoisha,
		FeePoisha:          fee,
		BalanceAfterPoisha: payer.BalancePoisha - total,
		CreatedAt:          toDhaka(now),
		AutoApproved:       req.AutoApproved,
	}}, nil
}

// storedExecution returns the first result for an idempotency key, if one exists.
func (s *Service) storedExecution(ctx context.Context, q *gen.Queries, key string) (Execution, bool, *Error) {
	r, err := q.GetTransactionByIdempotencyKey(ctx, key)
	if errors.Is(err, sql.ErrNoRows) {
		return Execution{}, false, nil
	}
	if err != nil {
		return Execution{}, false, s.internal(ctx, "execute_transaction", err)
	}
	return Execution{Steps: doneSteps(), Receipt: Receipt{
		TransactionCode:    r.Code,
		Action:             r.Kind,
		Counterparty:       Counterparty{Name: nullable(r.CounterpartyName), Number: r.CounterpartyNumber, Operator: nullable(r.Operator)},
		AmountPoisha:       r.AmountPoisha,
		FeePoisha:          r.FeePoisha,
		BalanceAfterPoisha: r.BalanceAfterPoisha,
		CreatedAt:          toDhaka(r.CreatedAt),
		AutoApproved:       r.AutoApproved == 1,
	}}, true, nil
}

// party is the checked counterparty of a money move.
type party struct {
	accountID string // credited account; empty for mobile_recharge
	name      string
	number    string
	operator  string
}

// counterparty checks the receiver, agent, or phone for the action.
func (s *Service) counterparty(ctx context.Context, q *gen.Queries, payerID string, req ExecuteRequest) (party, *Error) {
	number, _ := NormalizeNumber(req.CounterpartyNumber)
	valid := ValidNumber(number)

	if req.Action == ActionMobileRecharge {
		op, known := OperatorFor(number)
		if !valid || !known {
			return party{}, &Error{Code: CodeInvalidPhone, Message: "That is not a valid mobile number."}
		}
		return party{number: number, operator: op}, nil
	}

	notFound := &Error{Code: CodeReceiverNotFound, Message: "No customer has that number."}
	if req.Action == ActionCashOut {
		notFound = &Error{Code: CodeAgentNotFound, Message: "No agent has that number."}
	}
	if !valid {
		return party{}, notFound
	}
	acc, err := q.GetAccountByNumber(ctx, number)
	if errors.Is(err, sql.ErrNoRows) {
		return party{}, notFound
	}
	if err != nil {
		return party{}, s.internal(ctx, "execute_transaction", err)
	}
	switch {
	case req.Action == ActionSendMoney && acc.ID == payerID:
		return party{}, &Error{Code: CodeSelfTransfer, Message: "You cannot send money to your own number."}
	case req.Action == ActionSendMoney && acc.Type != "customer":
		return party{}, notFound
	case req.Action == ActionCashOut && acc.Type != "agent":
		return party{}, &Error{Code: CodeNotAnAgent, Message: "That number belongs to a customer, not an agent."}
	}
	return party{accountID: acc.ID, name: acc.Name, number: acc.Number}, nil
}

// stepError attaches the processing steps to e: every label done except the last, which failed.
func stepError(e *Error, labels ...string) *Error {
	steps := make([]Step, len(labels))
	for i, l := range labels {
		steps[i] = Step{Label: l, Status: StepDone}
	}
	steps[len(steps)-1].Status = StepFailed
	e.Details = []any{map[string]any{"steps": steps}}
	return e
}

func doneSteps() []Step {
	return []Step{
		{Label: StepVerifyingPin, Status: StepDone},
		{Label: StepProcessing, Status: StepDone},
		{Label: StepProcessed, Status: StepDone},
	}
}

const codeAlphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

// newCode returns a public transaction code: TX + 8 random A-Z0-9.
func newCode() (string, error) {
	b := []byte("TX00000000")
	for i := 2; i < len(b); i++ {
		n, err := rand.Int(rand.Reader, big.NewInt(int64(len(codeAlphabet))))
		if err != nil {
			return "", err
		}
		b[i] = codeAlphabet[n.Int64()]
	}
	return string(b), nil
}

func nowStored() string { return time.Now().UTC().Format(storedTimeLayout) }

func boolInt(b bool) int64 {
	if b {
		return 1
	}
	return 0
}

func nullString(v string) sql.NullString { return sql.NullString{String: v, Valid: v != ""} }
