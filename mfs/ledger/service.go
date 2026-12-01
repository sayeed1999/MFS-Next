package ledger

import (
	"context"
	"database/sql"
	"errors"
	"log/slog"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/sayeed1999/mfs-next/mfs/gen"
)

// dbTimeout bounds every database call.
const dbTimeout = 3 * time.Second

// Limits from contracts/api.md.
const (
	maxQueryLen        = 60
	minTransactionsReq = 1
	maxTransactionsReq = 10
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
