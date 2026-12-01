package seed

import (
	"context"
	"database/sql"
	"errors"
	"path/filepath"
	"reflect"
	"regexp"
	"strings"
	"testing"

	"github.com/golang-migrate/migrate/v4"
	migratesqlite "github.com/golang-migrate/migrate/v4/database/sqlite"
	"github.com/golang-migrate/migrate/v4/source/iofs"
	_ "modernc.org/sqlite"

	"github.com/sayeed1999/mfs-next/mfs/migrations"
)

func newTestDB(t *testing.T) *sql.DB {
	t.Helper()
	path := filepath.Join(t.TempDir(), "mfs.db")
	db, err := sql.Open("sqlite", "file:"+path+
		"?_pragma=foreign_keys(1)&_pragma=journal_mode(WAL)&_pragma=busy_timeout(5000)")
	if err != nil {
		t.Fatal(err)
	}
	db.SetMaxOpenConns(1)
	t.Cleanup(func() { _ = db.Close() })

	src, err := iofs.New(migrations.FS, ".")
	if err != nil {
		t.Fatal(err)
	}
	drv, err := migratesqlite.WithInstance(db, &migratesqlite.Config{})
	if err != nil {
		t.Fatal(err)
	}
	m, err := migrate.NewWithInstance("iofs", src, "sqlite", drv)
	if err != nil {
		t.Fatal(err)
	}
	if err := m.Up(); err != nil && !errors.Is(err, migrate.ErrNoChange) {
		t.Fatal(err)
	}
	return db
}

func count(t *testing.T, db *sql.DB, query string, args ...any) int {
	t.Helper()
	var n int
	if err := db.QueryRow(query, args...).Scan(&n); err != nil {
		t.Fatalf("%s: %v", query, err)
	}
	return n
}

func tableCounts(t *testing.T, db *sql.DB) map[string]int {
	t.Helper()
	out := map[string]int{}
	for _, table := range []string{"accounts", "transactions", "auto_approve_settings"} {
		out[table] = count(t, db, "SELECT count(*) FROM "+table)
	}
	return out
}

func TestSeedIfEmptyDemo(t *testing.T) {
	ctx := context.Background()
	db := newTestDB(t)
	if err := SeedIfEmpty(ctx, db, ModeDemo); err != nil {
		t.Fatal(err)
	}

	if n := count(t, db, `SELECT count(*) FROM accounts WHERE type = 'customer'`); n != 20 {
		t.Errorf("customers = %d, want 20", n)
	}
	if n := count(t, db, `SELECT count(*) FROM accounts WHERE type = 'agent'`); n != 3 {
		t.Errorf("agents = %d, want 3", n)
	}
	if n := count(t, db, `SELECT count(DISTINCT lower(name)) FROM accounts`); n != 23 {
		t.Errorf("distinct names = %d, want 23", n)
	}
	if n := count(t, db, `SELECT count(DISTINCT number) FROM accounts`); n != 23 {
		t.Errorf("distinct numbers = %d, want 23", n)
	}

	numberRe := regexp.MustCompile(`^01[0-9]{9}$`)
	rows, err := db.Query(`SELECT name, number FROM accounts`)
	if err != nil {
		t.Fatal(err)
	}
	rafiqs := map[string]string{}
	for rows.Next() {
		var name, number string
		if err := rows.Scan(&name, &number); err != nil {
			t.Fatal(err)
		}
		if !numberRe.MatchString(number) {
			t.Errorf("%s number %q is not 11 digits starting 01", name, number)
		}
		if strings.HasPrefix(name, "Rafiq ") {
			rafiqs[name] = number
		}
	}
	if err := rows.Err(); err != nil {
		t.Fatal(err)
	}
	_ = rows.Close()
	if len(rafiqs) != 2 || rafiqs["Rafiq Ahmed"] == "" || rafiqs["Rafiq Hasan"] == "" ||
		rafiqs["Rafiq Ahmed"] == rafiqs["Rafiq Hasan"] {
		t.Errorf("want two Rafiqs with different numbers, got %v", rafiqs)
	}

	if n := count(t, db, `SELECT count(*) FROM accounts WHERE type = 'customer' AND demo_pin <> '12345'`); n != 0 {
		t.Errorf("%d customers without demo PIN 12345", n)
	}
	if n := count(t, db, `SELECT count(*) FROM auto_approve_settings`); n != 0 {
		t.Errorf("auto-approve rows = %d, want 0", n)
	}
	for _, kind := range []string{kindSend, kindCashOut, kindRecharge} {
		if n := count(t, db, `SELECT count(*) FROM transactions WHERE kind = ?`, kind); n == 0 {
			t.Errorf("no %s transactions", kind)
		}
	}
	if n := count(t, db, `SELECT count(*) FROM transactions
		WHERE created_at < strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '-14 days')
		   OR created_at > strftime('%Y-%m-%dT%H:%M:%fZ', 'now')`); n != 0 {
		t.Errorf("%d transactions outside the last 14 days", n)
	}

	// Each customer: 2 to 4 transactions; balance = 50000 + in - out - fees.
	type check struct {
		name                       string
		balance, in, out, fees, nb int64
	}
	crow, err := db.Query(`
		SELECT a.name, a.balance_poisha,
		  (SELECT coalesce(sum(amount_poisha), 0) FROM transactions WHERE counterparty_account_id = a.id),
		  (SELECT coalesce(sum(amount_poisha), 0) FROM transactions WHERE account_id = a.id),
		  (SELECT coalesce(sum(fee_poisha), 0) FROM transactions WHERE account_id = a.id),
		  (SELECT count(*) FROM transactions WHERE account_id = a.id OR counterparty_account_id = a.id)
		FROM accounts a WHERE a.type = 'customer'`)
	if err != nil {
		t.Fatal(err)
	}
	var checks []check
	for crow.Next() {
		var c check
		if err := crow.Scan(&c.name, &c.balance, &c.in, &c.out, &c.fees, &c.nb); err != nil {
			t.Fatal(err)
		}
		checks = append(checks, c)
	}
	_ = crow.Close()
	for _, c := range checks {
		if c.nb < 2 || c.nb > 4 {
			t.Errorf("%s has %d transactions, want 2 to 4", c.name, c.nb)
		}
		if want := startBalancePoisha + c.in - c.out - c.fees; c.balance != want {
			t.Errorf("%s balance %d, want %d", c.name, c.balance, want)
		}
	}

	// Agents: 0 plus their cash-outs.
	if n := count(t, db, `SELECT count(*) FROM accounts a WHERE a.type = 'agent' AND a.balance_poisha <>
		(SELECT coalesce(sum(amount_poisha), 0) FROM transactions WHERE counterparty_account_id = a.id)`); n != 0 {
		t.Errorf("%d agents with a balance not equal to their cash-outs", n)
	}

	// Seed facts in docs/schema.md.
	facts := map[string]int64{
		"Nadia Akter": 18222, "Rafiq Ahmed": 62500, "Rafiq Hasan": 39815, "Kamal Hossain": 19537,
		"Nusrat Jahan": 73000, "Mirpur Telecom": 23000, "Dhanmondi Store": 52000, "Uttara Point": 70000,
	}
	for name, want := range facts {
		if got := int64(count(t, db, `SELECT balance_poisha FROM accounts WHERE name = ?`, name)); got != want {
			t.Errorf("%s balance %d, want %d", name, got, want)
		}
	}
	if got := tableCounts(t, db); got["transactions"] != 33 {
		t.Errorf("transactions = %d, want 33", got["transactions"])
	}
}

func TestSeedIfEmptyTwiceAddsNothing(t *testing.T) {
	ctx := context.Background()
	db := newTestDB(t)
	if err := SeedIfEmpty(ctx, db, ModeDemo); err != nil {
		t.Fatal(err)
	}
	first := tableCounts(t, db)
	if err := SeedIfEmpty(ctx, db, ModeDemo); err != nil {
		t.Fatal(err)
	}
	if second := tableCounts(t, db); !reflect.DeepEqual(first, second) {
		t.Errorf("second run changed counts: %v -> %v", first, second)
	}
	t.Logf("row counts: %v", first)
}

func TestSeedReferenceAndOffInsertNothing(t *testing.T) {
	ctx := context.Background()
	db := newTestDB(t)
	for _, mode := range []string{ModeReference, ModeOff} {
		if err := SeedIfEmpty(ctx, db, mode); err != nil {
			t.Fatal(err)
		}
	}
	if n := count(t, db, `SELECT count(*) FROM accounts`); n != 0 {
		t.Errorf("accounts = %d, want 0", n)
	}
	if err := SeedIfEmpty(ctx, db, "bogus"); err == nil {
		t.Error("unknown mode: want error")
	}
}

type snapshot struct {
	Accounts     []string
	Transactions []string
	Settings     int
}

func takeSnapshot(t *testing.T, db *sql.DB) snapshot {
	t.Helper()
	var s snapshot
	collect := func(query string) []string {
		rows, err := db.Query(query)
		if err != nil {
			t.Fatal(err)
		}
		defer func() { _ = rows.Close() }()
		var out []string
		for rows.Next() {
			var v string
			if err := rows.Scan(&v); err != nil {
				t.Fatal(err)
			}
			out = append(out, v)
		}
		return out
	}
	s.Accounts = collect(`SELECT id || '|' || type || '|' || name || '|' || number || '|' ||
		balance_poisha || '|' || coalesce(demo_pin, '') FROM accounts ORDER BY id`)
	s.Transactions = collect(`SELECT code || '|' || kind || '|' || account_id || '|' ||
		coalesce(counterparty_account_id, '') || '|' || counterparty_number || '|' || coalesce(operator, '') || '|' ||
		amount_poisha || '|' || fee_poisha || '|' || balance_after_poisha || '|' || auto_approved
		FROM transactions ORDER BY code`)
	s.Settings = count(t, db, `SELECT count(*) FROM auto_approve_settings`)
	return s
}

func TestResetRestoresFreshSeed(t *testing.T) {
	ctx := context.Background()
	db := newTestDB(t)
	if err := SeedIfEmpty(ctx, db, ModeDemo); err != nil {
		t.Fatal(err)
	}
	fresh := takeSnapshot(t, db)

	var nadia string
	if err := db.QueryRow(`SELECT id FROM accounts WHERE name = 'Nadia Akter'`).Scan(&nadia); err != nil {
		t.Fatal(err)
	}
	if _, err := db.Exec(`UPDATE accounts SET balance_poisha = 1 WHERE id = ?`, nadia); err != nil {
		t.Fatal(err)
	}
	if _, err := db.Exec(`INSERT INTO auto_approve_settings (id, account_id, action, enabled)
		VALUES ('0190a000-0000-7000-8000-000000000001', ?, 'send_money', 1)`, nadia); err != nil {
		t.Fatal(err)
	}
	if reflect.DeepEqual(fresh, takeSnapshot(t, db)) {
		t.Fatal("changes did not take effect")
	}

	if err := Reset(ctx, db); err != nil {
		t.Fatal(err)
	}
	if got := takeSnapshot(t, db); !reflect.DeepEqual(fresh, got) {
		t.Errorf("reset did not restore the fresh seed\nwant %v\ngot  %v", fresh, got)
	}
}

func TestIdempotencyKeyIsUnique(t *testing.T) {
	ctx := context.Background()
	db := newTestDB(t)
	if err := SeedIfEmpty(ctx, db, ModeDemo); err != nil {
		t.Fatal(err)
	}
	var from, to string
	if err := db.QueryRow(`SELECT id FROM accounts WHERE name = 'Nadia Akter'`).Scan(&from); err != nil {
		t.Fatal(err)
	}
	if err := db.QueryRow(`SELECT id FROM accounts WHERE name = 'Rafiq Ahmed'`).Scan(&to); err != nil {
		t.Fatal(err)
	}
	const ins = `INSERT INTO transactions (id, code, kind, account_id, counterparty_account_id,
		counterparty_number, amount_poisha, fee_poisha, balance_after_poisha, idempotency_key)
		VALUES (?, ?, 'send_money', ?, ?, '01812345678', 5000, 0, 13222, 'same-key')`
	if _, err := db.Exec(ins, "0190a000-0000-7000-8000-0000000000a1", "TXAAAAAAA1", from, to); err != nil {
		t.Fatal(err)
	}
	_, err := db.Exec(ins, "0190a000-0000-7000-8000-0000000000a2", "TXAAAAAAA2", from, to)
	if err == nil || !strings.Contains(err.Error(), "UNIQUE") {
		t.Fatalf("second insert with the same idempotency_key: got %v, want UNIQUE failure", err)
	}
}

func TestChecksRejectBadRows(t *testing.T) {
	ctx := context.Background()
	db := newTestDB(t)
	if err := SeedIfEmpty(ctx, db, ModeDemo); err != nil {
		t.Fatal(err)
	}
	var nadia, agent string
	if err := db.QueryRow(`SELECT id FROM accounts WHERE name = 'Nadia Akter'`).Scan(&nadia); err != nil {
		t.Fatal(err)
	}
	if err := db.QueryRow(`SELECT id FROM accounts WHERE name = 'Mirpur Telecom'`).Scan(&agent); err != nil {
		t.Fatal(err)
	}
	cases := map[string]string{
		"negative balance":    `UPDATE accounts SET balance_poisha = -1 WHERE id = '` + nadia + `'`,
		"duplicate name ci":   `INSERT INTO accounts (id, type, name, number, demo_pin) VALUES ('x1', 'customer', 'nadia akter', '01700000000', '12345')`,
		"bad number":          `INSERT INTO accounts (id, type, name, number, demo_pin) VALUES ('x2', 'customer', 'New Person', '0171234', '12345')`,
		"agent with pin":      `INSERT INTO accounts (id, type, name, number, demo_pin) VALUES ('x3', 'agent', 'New Agent', '01700000001', '12345')`,
		"wrong cash-out fee":  `INSERT INTO transactions (id, code, kind, account_id, counterparty_account_id, counterparty_number, amount_poisha, fee_poisha, balance_after_poisha, idempotency_key) VALUES ('t1', 'TXBBBBBBB1', 'cash_out', '` + nadia + `', '` + agent + `', '01755000111', 10000, 100, 0, 'k1')`,
		"self transfer":       `INSERT INTO transactions (id, code, kind, account_id, counterparty_account_id, counterparty_number, amount_poisha, balance_after_poisha, idempotency_key) VALUES ('t2', 'TXBBBBBBB2', 'send_money', '` + nadia + `', '` + nadia + `', '01711234567', 1000, 0, 'k2')`,
		"recharge too big":    `INSERT INTO transactions (id, code, kind, account_id, counterparty_number, operator, amount_poisha, balance_after_poisha, idempotency_key) VALUES ('t3', 'TXBBBBBBB3', 'mobile_recharge', '` + nadia + `', '01711234567', 'Grameenphone', 100100, 0, 'k3')`,
		"bad code":            `INSERT INTO transactions (id, code, kind, account_id, counterparty_number, operator, amount_poisha, balance_after_poisha, idempotency_key) VALUES ('t4', 'TXabc', 'mobile_recharge', '` + nadia + `', '01711234567', 'Grameenphone', 2000, 0, 'k4')`,
		"bad action":          `INSERT INTO auto_approve_settings (id, account_id, action) VALUES ('s1', '` + nadia + `', 'pay_bill')`,
		"delete with history": `DELETE FROM accounts WHERE id = '` + nadia + `'`,
	}
	for name, stmt := range cases {
		if _, err := db.Exec(stmt); err == nil {
			t.Errorf("%s: statement succeeded, want constraint failure", name)
		}
	}
}
