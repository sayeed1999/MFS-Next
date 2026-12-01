// Package seed fills the ledger with demo data (SEED_MODE=demo) and resets it.
// Plain parameterized SQL; see docs/schema.md, Seed facts.
package seed

import (
	"context"
	"database/sql"
	"encoding/binary"
	"fmt"
	"math/rand/v2"
	"time"

	"github.com/google/uuid"
)

// Seed modes (SEED_MODE).
const (
	ModeDemo      = "demo"
	ModeReference = "reference"
	ModeOff       = "off"
)

// Fixed random seed: the same ids and codes on every run.
const (
	randSeed1 = 20261202
	randSeed2 = 1
)

// accountIDEpoch is the fixed UUIDv7 timestamp for seeded accounts, so their ids survive a reset.
var accountIDEpoch = time.Date(2026, 1, 1, 0, 0, 0, 0, time.UTC)

const timeLayout = "2006-01-02T15:04:05.000Z"

// SeedIfEmpty inserts the demo data when mode is demo and no account exists.
// It does nothing when accounts exist, so restarts keep balances and history (R-01).
// Modes reference and off insert nothing: the ledger needs no reference rows.
func SeedIfEmpty(ctx context.Context, db *sql.DB, mode string) error {
	switch mode {
	case ModeDemo:
	case ModeReference, ModeOff:
		return nil
	default:
		return fmt.Errorf("seed: unknown mode %q", mode)
	}

	tx, err := db.BeginTx(ctx, nil)
	if err != nil {
		return fmt.Errorf("seed: begin: %w", err)
	}
	defer func() { _ = tx.Rollback() }()

	var n int
	if err := tx.QueryRowContext(ctx, `SELECT count(*) FROM accounts`).Scan(&n); err != nil {
		return fmt.Errorf("seed: count accounts: %w", err)
	}
	if n > 0 {
		return nil
	}
	if err := insertDemo(ctx, tx, time.Now().UTC()); err != nil {
		return err
	}
	if err := tx.Commit(); err != nil {
		return fmt.Errorf("seed: commit: %w", err)
	}
	return nil
}

// Reset deletes every row and re-inserts the demo data in one transaction (R-01).
func Reset(ctx context.Context, db *sql.DB) error {
	tx, err := db.BeginTx(ctx, nil)
	if err != nil {
		return fmt.Errorf("reset: begin: %w", err)
	}
	defer func() { _ = tx.Rollback() }()

	for _, table := range []string{"auto_approve_settings", "transactions", "accounts"} {
		if _, err := tx.ExecContext(ctx, `DELETE FROM `+table); err != nil {
			return fmt.Errorf("reset: delete %s: %w", table, err)
		}
	}
	if err := insertDemo(ctx, tx, time.Now().UTC()); err != nil {
		return err
	}
	if err := tx.Commit(); err != nil {
		return fmt.Errorf("reset: commit: %w", err)
	}
	return nil
}

type seededAccount struct {
	id      string
	name    string
	number  string
	balance int64
}

// insertDemo writes the 23 accounts and the past transactions. now is the seed run time.
func insertDemo(ctx context.Context, tx *sql.Tx, now time.Time) error {
	rng := rand.New(rand.NewPCG(randSeed1, randSeed2))

	customers := make([]*seededAccount, len(demoCustomers))
	for i, c := range demoCustomers {
		customers[i] = &seededAccount{
			id:      fixedV7(accountIDEpoch.Add(time.Duration(i)*time.Millisecond), rng).String(),
			name:    c.name,
			number:  c.number,
			balance: startBalancePoisha,
		}
	}
	agents := make([]*seededAccount, len(demoAgents))
	for i, a := range demoAgents {
		agents[i] = &seededAccount{
			id:     fixedV7(accountIDEpoch.Add(time.Duration(100+i)*time.Millisecond), rng).String(),
			name:   a.name,
			number: a.number,
		}
	}

	// Apply the history oldest first, so balance_after_poisha is the running balance.
	type row struct {
		id, code, kind, accountID, number, createdAt string
		counterpartyID, operator                     sql.NullString
		amount, fee, balanceAfter                    int64
		idempotencyKey                               string
	}
	rows := make([]row, 0, len(demoHistory))
	codes := make(map[string]bool, len(demoHistory))
	for _, h := range demoHistory {
		createdAt := now.Add(-h.ago).Truncate(time.Millisecond)
		from := customers[h.from]
		amount := h.taka * 100
		r := row{
			id:             fixedV7(createdAt, rng).String(),
			code:           newCode(rng, codes),
			kind:           h.kind,
			accountID:      from.id,
			amount:         amount,
			createdAt:      createdAt.Format(timeLayout),
			idempotencyKey: fixedV7(createdAt, rng).String(),
		}
		switch h.kind {
		case kindSend:
			to := customers[h.to]
			r.counterpartyID = sql.NullString{String: to.id, Valid: true}
			r.number = to.number
			to.balance += amount
		case kindCashOut:
			to := agents[h.to]
			r.counterpartyID = sql.NullString{String: to.id, Valid: true}
			r.number = to.number
			r.fee = cashOutFee(amount)
			to.balance += amount
		case kindRecharge:
			op, ok := operatorFor(h.phone)
			if !ok {
				return fmt.Errorf("seed: no operator for %s", h.phone)
			}
			r.number = h.phone
			r.operator = sql.NullString{String: op, Valid: true}
		default:
			return fmt.Errorf("seed: unknown kind %q", h.kind)
		}
		from.balance -= amount + r.fee
		if from.balance < 0 {
			return fmt.Errorf("seed: %s would go below zero", from.name)
		}
		r.balanceAfter = from.balance
		rows = append(rows, r)
	}

	accountsAt := now.Add(-14 * day).Truncate(time.Millisecond).Format(timeLayout)
	const insertAccount = `INSERT INTO accounts
		(id, type, name, number, balance_poisha, demo_pin, created_at, updated_at)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?)
		ON CONFLICT DO NOTHING`
	for _, c := range customers {
		if _, err := tx.ExecContext(ctx, insertAccount,
			c.id, "customer", c.name, c.number, c.balance, demoPIN, accountsAt, accountsAt); err != nil {
			return fmt.Errorf("seed: insert customer %s: %w", c.name, err)
		}
	}
	for _, a := range agents {
		if _, err := tx.ExecContext(ctx, insertAccount,
			a.id, "agent", a.name, a.number, a.balance, nil, accountsAt, accountsAt); err != nil {
			return fmt.Errorf("seed: insert agent %s: %w", a.name, err)
		}
	}

	const insertTx = `INSERT INTO transactions
		(id, code, kind, account_id, counterparty_account_id, counterparty_number, operator,
		 amount_poisha, fee_poisha, balance_after_poisha, auto_approved, idempotency_key,
		 created_at, updated_at)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
		ON CONFLICT DO NOTHING`
	for _, r := range rows {
		if _, err := tx.ExecContext(ctx, insertTx,
			r.id, r.code, r.kind, r.accountID, r.counterpartyID, r.number, r.operator,
			r.amount, r.fee, r.balanceAfter, r.idempotencyKey, r.createdAt, r.createdAt); err != nil {
			return fmt.Errorf("seed: insert transaction %s: %w", r.code, err)
		}
	}
	return nil
}

// cashOutFee is 1.85% rounded half up (architecture section 8). Seed-only copy;
// the ledger's fees.go (T-07) is the runtime source. The fee check constraint keeps both equal.
func cashOutFee(amountPoisha int64) int64 {
	return (amountPoisha*185 + 5000) / 10000
}

// operatorFor maps the first 3 digits to the operator (architecture section 8). Seed-only copy.
func operatorFor(number string) (string, bool) {
	if len(number) < 3 {
		return "", false
	}
	switch number[:3] {
	case "017", "013":
		return "Grameenphone", true
	case "019", "014":
		return "Banglalink", true
	case "018", "016":
		return "Robi/Airtel", true
	case "015":
		return "Teletalk", true
	}
	return "", false
}

const codeAlphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

// newCode returns a public transaction code: TX + 8 of A-Z0-9, unique within this seed.
func newCode(rng *rand.Rand, used map[string]bool) string {
	for {
		b := []byte("TX00000000")
		for i := 2; i < len(b); i++ {
			b[i] = codeAlphabet[rng.IntN(len(codeAlphabet))]
		}
		code := string(b)
		if !used[code] {
			used[code] = true
			return code
		}
	}
}

// fixedV7 builds a UUIDv7 from t and random bits from rng, so seeded ids are repeatable.
func fixedV7(t time.Time, rng *rand.Rand) uuid.UUID {
	var u uuid.UUID
	var ms [8]byte
	binary.BigEndian.PutUint64(ms[:], uint64(t.UnixMilli()))
	copy(u[0:6], ms[2:8])
	binary.BigEndian.PutUint16(u[6:8], uint16(rng.Uint32()))
	binary.BigEndian.PutUint64(u[8:16], rng.Uint64())
	u[6] = (u[6] & 0x0f) | 0x70 // version 7
	u[8] = (u[8] & 0x3f) | 0x80 // RFC 4122 variant
	return u
}
