package main

import (
	"bytes"
	"context"
	"database/sql"
	"encoding/json"
	"strings"
	"sync"
	"testing"

	"github.com/google/uuid"
	"github.com/modelcontextprotocol/go-sdk/mcp"
)

// T-07 acceptance tests. Test data: Sumi Das and Masud Rana set to 50000 poisha.
const (
	numA       = "01512345670" // Sumi Das
	numB       = "01615678904" // Masud Rana
	numNusrat  = "01712345601"
	numAgent   = "01755000111" // Mirpur Telecom
	goodPin    = "12345"
	unknown017 = "01799999999"
)

type moneyEnv struct {
	t    *testing.T
	cs   *mcp.ClientSession
	db   *sql.DB
	logs *syncBuffer
}

type syncBuffer struct {
	mu sync.Mutex
	b  bytes.Buffer
}

func (s *syncBuffer) Write(p []byte) (int, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.b.Write(p)
}

func (s *syncBuffer) String() string {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.b.String()
}

func newMoneyEnv(t *testing.T) *moneyEnv {
	t.Helper()
	logs := &syncBuffer{}
	srv, db := newTestEnv(t, logs)
	e := &moneyEnv{t: t, cs: connect(t, srv), db: db, logs: logs}
	for _, n := range []string{numA, numB} {
		if _, err := db.Exec(`UPDATE accounts SET balance_poisha = 50000 WHERE number = ?`, n); err != nil {
			t.Fatal(err)
		}
	}
	return e
}

func (e *moneyEnv) id(number string) string { return customerID(e.t, e.cs, number) }

func (e *moneyEnv) balance(number string) int64 {
	e.t.Helper()
	var b int64
	if err := e.db.QueryRow(`SELECT balance_poisha FROM accounts WHERE number = ?`, number).Scan(&b); err != nil {
		e.t.Fatal(err)
	}
	return b
}

func (e *moneyEnv) txCount() int {
	e.t.Helper()
	var n int
	if err := e.db.QueryRow(`SELECT count(*) FROM transactions`).Scan(&n); err != nil {
		e.t.Fatal(err)
	}
	return n
}

type quoteData struct {
	Fee          int64 `json:"fee_poisha"`
	Total        int64 `json:"total_poisha"`
	Balance      int64 `json:"balance_poisha"`
	BalanceAfter int64 `json:"balance_after_poisha"`
	Sufficient   bool  `json:"sufficient"`
}

type receiptData struct {
	Code         string `json:"transaction_code"`
	Action       string `json:"action"`
	Counterparty struct {
		Name     *string `json:"name"`
		Number   string  `json:"number"`
		Operator *string `json:"operator"`
	} `json:"counterparty"`
	Amount       int64  `json:"amount_poisha"`
	Fee          int64  `json:"fee_poisha"`
	BalanceAfter int64  `json:"balance_after_poisha"`
	CreatedAt    string `json:"created_at"`
	AutoApproved bool   `json:"auto_approved"`
}

type stepData struct {
	Label  string `json:"label"`
	Status string `json:"status"`
}

type execData struct {
	Steps   []stepData  `json:"steps"`
	Receipt receiptData `json:"receipt"`
}

func (e *moneyEnv) quote(customerNum, action string, amount int64) (envelope, quoteData) {
	e.t.Helper()
	env, _ := call(e.t, e.cs, "quote", map[string]any{
		"customer_id": e.id(customerNum), "action": action, "amount_poisha": amount,
	})
	var d quoteData
	if env.OK {
		if err := json.Unmarshal(env.Data, &d); err != nil {
			e.t.Fatal(err)
		}
	}
	return env, d
}

func (e *moneyEnv) execute(customerNum, action string, amount int64, to, pin, key string) (envelope, execData) {
	e.t.Helper()
	env, _ := call(e.t, e.cs, "execute_transaction", map[string]any{
		"customer_id": e.id(customerNum), "action": action, "amount_poisha": amount,
		"counterparty_number": to, "pin": pin, "idempotency_key": key, "auto_approved": false,
	})
	var d execData
	if env.OK {
		if err := json.Unmarshal(env.Data, &d); err != nil {
			e.t.Fatal(err)
		}
	}
	return env, d
}

func failedSteps(t *testing.T, env envelope) []stepData {
	t.Helper()
	if len(env.Error.Details) != 1 {
		t.Fatalf("details = %+v", env.Error.Details)
	}
	raw, _ := json.Marshal(env.Error.Details[0])
	var d struct {
		Steps []stepData `json:"steps"`
	}
	if err := json.Unmarshal(raw, &d); err != nil {
		t.Fatal(err)
	}
	return d.Steps
}

func TestQuoteCashOut(t *testing.T) {
	e := newMoneyEnv(t)
	env, q := e.quote(numA, "cash_out", 10000)
	if !env.OK || q.Fee != 185 || q.Total != 10185 || q.Balance != 50000 || q.BalanceAfter != 39815 || !q.Sufficient {
		t.Fatalf("cash_out 10000: %+v %+v", env.Error, q)
	}
	env, q = e.quote(numA, "cash_out", 49500)
	if !env.OK || q.Fee != 916 || q.Total != 50416 || q.Sufficient {
		t.Fatalf("cash_out 49500: %+v %+v", env.Error, q)
	}
	env, q = e.quote(numA, "send_money", 5000)
	if !env.OK || q.Fee != 0 || q.Total != 5000 || !q.Sufficient {
		t.Fatalf("send_money 5000: %+v %+v", env.Error, q)
	}
}

func TestQuoteLimits(t *testing.T) {
	e := newMoneyEnv(t)
	env, _ := e.quote(numA, "send_money", 900)
	if env.OK || env.Error.Code != "AMOUNT_OUT_OF_RANGE" {
		t.Fatalf("send 900: %+v", env.Error)
	}
	raw, _ := json.Marshal(env.Error.Details)
	var lim []map[string]int64
	if err := json.Unmarshal(raw, &lim); err != nil || len(lim) != 1 || len(lim[0]) != 2 ||
		lim[0]["min_poisha"] != 1000 || lim[0]["max_poisha"] != 2500000 {
		t.Fatalf("send 900 details: %s", raw)
	}
	env, _ = e.quote(numA, "mobile_recharge", 150000)
	if env.OK || env.Error.Code != "AMOUNT_OUT_OF_RANGE" {
		t.Fatalf("recharge 150000: %+v", env.Error)
	}
	env, _ = e.quote(numA, "send_money", 1050)
	if env.OK || env.Error.Code != "VALIDATION_ERROR" {
		t.Fatalf("send 1050: %+v", env.Error)
	}
	env, _ = e.quote(numA, "bill_pay", 1000)
	if env.OK || env.Error.Code != "VALIDATION_ERROR" {
		t.Fatalf("unknown action: %+v", env.Error)
	}
	env, _ = call(t, e.cs, "quote", map[string]any{
		"customer_id": "00000000-0000-7000-8000-000000000000", "action": "send_money", "amount_poisha": 1000,
	})
	if env.OK || env.Error.Code != "CUSTOMER_NOT_FOUND" {
		t.Fatalf("unknown customer: %+v", env.Error)
	}
}

func TestExecuteSendMoney(t *testing.T) {
	e := newMoneyEnv(t)
	env, d := e.execute(numA, "send_money", 5000, numB, goodPin, uuid.NewString())
	if !env.OK {
		t.Fatalf("send: %+v", env.Error)
	}
	if e.balance(numA) != 45000 || e.balance(numB) != 55000 {
		t.Fatalf("balances A=%d B=%d", e.balance(numA), e.balance(numB))
	}
	if len(d.Steps) != 3 || d.Steps[0] != (stepData{"Verifying PIN", "done"}) ||
		d.Steps[1] != (stepData{"Processing payment", "done"}) || d.Steps[2] != (stepData{"Payment processed", "done"}) {
		t.Fatalf("steps %+v", d.Steps)
	}
	r := d.Receipt
	if len(r.Code) != 10 || !strings.HasPrefix(r.Code, "TX") || r.Action != "send_money" || r.Fee != 0 ||
		r.BalanceAfter != 45000 || r.Counterparty.Name == nil || *r.Counterparty.Name != "Masud Rana" ||
		r.Counterparty.Operator != nil || !strings.HasSuffix(r.CreatedAt, "+06:00") {
		t.Fatalf("receipt %+v", r)
	}

	dir := func(number string) string {
		env, _ := call(t, e.cs, "get_transactions", map[string]any{"customer_id": e.id(number), "limit": 1})
		var td struct {
			Items []struct {
				Code      string `json:"transaction_code"`
				Direction string `json:"direction"`
			} `json:"items"`
		}
		if err := json.Unmarshal(env.Data, &td); err != nil || len(td.Items) != 1 || td.Items[0].Code != r.Code {
			t.Fatalf("history %s: %s", number, env.Data)
		}
		return td.Items[0].Direction
	}
	if dir(numA) != "out" || dir(numB) != "in" {
		t.Fatal("directions wrong")
	}

	logs := e.logs.String()
	for _, step := range []string{"Verifying PIN", "Processing payment", "Payment processed"} {
		if !logLineHas(logs, step, r.Code) {
			t.Fatalf("no %q log with %s and request_id:\n%s", step, r.Code, logs)
		}
	}
	if strings.Contains(logs, goodPin) {
		t.Fatal("PIN logged")
	}
}

// logLineHas reports whether one log line has msg, the transaction code, and a non-empty request id.
func logLineHas(logs, msg, code string) bool {
	for _, line := range strings.Split(logs, "\n") {
		var l map[string]any
		if json.Unmarshal([]byte(line), &l) != nil {
			continue
		}
		rid, _ := l["request_id"].(string)
		if l["msg"] == msg && l["transaction_code"] == code && l["level"] == "INFO" && rid != "" {
			return true
		}
	}
	return false
}

func TestExecuteCashOut(t *testing.T) {
	e := newMoneyEnv(t)
	agentBefore := e.balance(numAgent)
	env, d := e.execute(numA, "cash_out", 10000, numAgent, goodPin, uuid.NewString())
	if !env.OK {
		t.Fatalf("cash out: %+v", env.Error)
	}
	if e.balance(numA) != 50000-10185 || e.balance(numAgent) != agentBefore+10000 {
		t.Fatalf("balances customer=%d agent=%d", e.balance(numA), e.balance(numAgent))
	}
	if d.Receipt.Fee != 185 || d.Receipt.BalanceAfter != 39815 || *d.Receipt.Counterparty.Name != "Mirpur Telecom" {
		t.Fatalf("receipt %+v", d.Receipt)
	}
}

func TestExecuteRecharge(t *testing.T) {
	e := newMoneyEnv(t)
	nusratBefore := e.balance(numNusrat)
	env, d := e.execute(numA, "mobile_recharge", 5000, numNusrat, goodPin, uuid.NewString())
	if !env.OK {
		t.Fatalf("recharge: %+v", env.Error)
	}
	if e.balance(numA) != 45000 || e.balance(numNusrat) != nusratBefore {
		t.Fatalf("balances sender=%d nusrat=%d", e.balance(numA), e.balance(numNusrat))
	}
	r := d.Receipt
	if r.Counterparty.Operator == nil || *r.Counterparty.Operator != "Grameenphone" || r.Counterparty.Name != nil ||
		r.Counterparty.Number != numNusrat {
		t.Fatalf("receipt %+v", r)
	}
	env, _ = e.execute(numA, "mobile_recharge", 5000, "01212345678", goodPin, uuid.NewString())
	if env.OK || env.Error.Code != "INVALID_PHONE" {
		t.Fatalf("bad phone: %+v", env.Error)
	}
}

func TestExecuteIdempotent(t *testing.T) {
	e := newMoneyEnv(t)
	before := e.txCount()
	key := uuid.NewString()
	_, first := e.execute(numA, "send_money", 5000, numB, goodPin, key)
	_, second := e.execute(numA, "send_money", 5000, numB, goodPin, key)
	if receiptJSON(first) != receiptJSON(second) || first.Receipt.Code == "" || len(second.Steps) != 3 {
		t.Fatalf("receipts differ: %+v vs %+v", first, second)
	}

	key2 := uuid.NewString()
	var wg sync.WaitGroup
	results := make([]execData, 4)
	for i := range results {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			res, err := e.cs.CallTool(context.Background(), &mcp.CallToolParams{Name: "execute_transaction", Arguments: map[string]any{
				"customer_id": e.id(numA), "action": "send_money", "amount_poisha": 1000,
				"counterparty_number": numB, "pin": goodPin, "idempotency_key": key2, "auto_approved": true,
			}})
			if err != nil || res.IsError {
				t.Errorf("concurrent call: %v %+v", err, res)
				return
			}
			raw, _ := json.Marshal(res.StructuredContent)
			var env struct {
				Data execData `json:"data"`
			}
			_ = json.Unmarshal(raw, &env)
			results[i] = env.Data
		}(i)
	}
	wg.Wait()
	for i := range results {
		if receiptJSON(results[i]) != receiptJSON(results[0]) || !results[i].Receipt.AutoApproved {
			t.Fatalf("concurrent receipts differ: %+v", results)
		}
	}
	if e.txCount() != before+2 || e.balance(numA) != 50000-5000-1000 || e.balance(numB) != 50000+5000+1000 {
		t.Fatalf("tx=%d A=%d B=%d", e.txCount()-before, e.balance(numA), e.balance(numB))
	}
}

func receiptJSON(d execData) string {
	raw, _ := json.Marshal(d.Receipt)
	return string(raw)
}

// settingsOf reads get_settings as a map.
func settingsOf(t *testing.T, cs *mcp.ClientSession, id string) map[string]bool {
	t.Helper()
	env, _ := call(t, cs, "get_settings", map[string]any{"customer_id": id})
	var s struct {
		AutoApprove map[string]bool `json:"auto_approve"`
	}
	if err := json.Unmarshal(env.Data, &s); err != nil || len(s.AutoApprove) != 3 {
		t.Fatalf("settings %s", env.Data)
	}
	return s.AutoApprove
}

func TestExecuteWrongPin(t *testing.T) {
	e := newMoneyEnv(t)
	before := e.txCount()
	env, _ := e.execute(numA, "send_money", 5000, numB, "99999", uuid.NewString())
	if env.OK || env.Error.Code != "PIN_INCORRECT" {
		t.Fatalf("wrong pin: %+v", env.Error)
	}
	steps := failedSteps(t, env)
	if len(steps) != 1 || steps[0] != (stepData{"Verifying PIN", "failed"}) {
		t.Fatalf("steps %+v", steps)
	}
	if e.balance(numA) != 50000 || e.balance(numB) != 50000 || e.txCount() != before {
		t.Fatal("money moved")
	}
	if strings.Contains(e.logs.String(), "99999") {
		t.Fatal("PIN logged")
	}
}

func TestExecuteCounterpartyErrors(t *testing.T) {
	e := newMoneyEnv(t)
	before := e.txCount()
	agentBefore := e.balance(numAgent)
	cases := []struct {
		action, to, code string
		amount           int64
	}{
		{"send_money", numA, "SELF_TRANSFER", 5000},
		{"send_money", numAgent, "RECEIVER_NOT_FOUND", 5000},
		{"cash_out", numB, "NOT_AN_AGENT", 10000},
		{"cash_out", unknown017, "AGENT_NOT_FOUND", 10000},
		{"send_money", numB, "INSUFFICIENT_BALANCE", 60000},
		{"send_money", numB, "AMOUNT_OUT_OF_RANGE", 900},
	}
	for _, c := range cases {
		env, _ := e.execute(numA, c.action, c.amount, c.to, goodPin, uuid.NewString())
		if env.OK || env.Error.Code != c.code {
			t.Fatalf("%s to %s: want %s, got %+v", c.action, c.to, c.code, env.Error)
		}
		steps := failedSteps(t, env)
		if len(steps) != 2 || steps[0].Status != "done" || steps[1] != (stepData{"Processing payment", "failed"}) {
			t.Fatalf("%s steps %+v", c.code, steps)
		}
	}
	if e.balance(numA) != 50000 || e.balance(numB) != 50000 || e.balance(numAgent) != agentBefore || e.txCount() != before {
		t.Fatal("money moved")
	}
}

func TestSetAutoApprove(t *testing.T) {
	e := newMoneyEnv(t)
	id := e.id(numA)
	env, _ := call(t, e.cs, "set_auto_approve", map[string]any{"customer_id": id, "action": "send_money", "enabled": true})
	if !env.OK {
		t.Fatalf("set: %+v", env.Error)
	}
	if s := settingsOf(t, e.cs, id); !s["send_money"] || s["cash_out"] || s["mobile_recharge"] {
		t.Fatalf("settings %v", s)
	}
	env, _ = call(t, e.cs, "set_auto_approve", map[string]any{"customer_id": id, "action": "send_money", "enabled": false})
	if !env.OK {
		t.Fatalf("set off: %+v", env.Error)
	}
	if s := settingsOf(t, e.cs, id); s["send_money"] || s["cash_out"] || s["mobile_recharge"] {
		t.Fatalf("settings off %v", s)
	}
	env, _ = call(t, e.cs, "set_auto_approve", map[string]any{"customer_id": id, "action": "bill_pay", "enabled": true})
	if env.OK || env.Error.Code != "VALIDATION_ERROR" {
		t.Fatalf("bad action: %+v", env.Error)
	}
	env, _ = call(t, e.cs, "set_auto_approve", map[string]any{"customer_id": e.id(numAgent), "action": "send_money", "enabled": true})
	if env.OK || env.Error.Code != "CUSTOMER_NOT_FOUND" {
		t.Fatalf("agent: %+v", env.Error)
	}
}

// snapshot is every account balance and history plus all settings, for comparing with the fresh seed.
func (e *moneyEnv) snapshot() string {
	e.t.Helper()
	var b strings.Builder
	rows, err := e.db.Query(`SELECT number, balance_poisha FROM accounts ORDER BY number`)
	if err != nil {
		e.t.Fatal(err)
	}
	type acc struct {
		number  string
		balance int64
	}
	var accs []acc
	for rows.Next() {
		var a acc
		if err := rows.Scan(&a.number, &a.balance); err != nil {
			e.t.Fatal(err)
		}
		accs = append(accs, a)
	}
	_ = rows.Close()
	for _, a := range accs {
		b.WriteString(a.number + " " + jsonNum(a.balance) + "\n")
	}
	tx, err := e.db.Query(`SELECT code, kind, account_id, amount_poisha, fee_poisha FROM transactions ORDER BY code`)
	if err != nil {
		e.t.Fatal(err)
	}
	for tx.Next() {
		var code, kind, acct string
		var amount, fee int64
		if err := tx.Scan(&code, &kind, &acct, &amount, &fee); err != nil {
			e.t.Fatal(err)
		}
		b.WriteString(code + kind + acct + jsonNum(amount) + jsonNum(fee) + "\n")
	}
	_ = tx.Close()
	var settings int
	_ = e.db.QueryRow(`SELECT count(*) FROM auto_approve_settings`).Scan(&settings)
	b.WriteString("settings " + jsonNum(int64(settings)))
	return b.String()
}

func jsonNum(n int64) string {
	raw, _ := json.Marshal(n)
	return string(raw)
}

func TestResetDemo(t *testing.T) {
	e := newMoneyEnv(t)
	env, _ := call(t, e.cs, "reset_demo", map[string]any{})
	var rd map[string]string
	if !env.OK || json.Unmarshal(env.Data, &rd) != nil || len(rd) != 1 || rd["status"] != "reset" {
		t.Fatalf("reset: %+v %s", env.Error, env.Data)
	}
	fresh := e.snapshot()
	idA := e.id(numA)

	if env, _ := e.execute(numA, "send_money", 5000, numB, goodPin, uuid.NewString()); !env.OK {
		t.Fatalf("send: %+v", env.Error)
	}
	if env, _ := e.execute(numA, "cash_out", 5000, numAgent, goodPin, uuid.NewString()); !env.OK {
		t.Fatalf("cash out: %+v", env.Error)
	}
	call(t, e.cs, "set_auto_approve", map[string]any{"customer_id": idA, "action": "cash_out", "enabled": true})
	if e.snapshot() == fresh {
		t.Fatal("nothing changed before reset")
	}

	env, _ = call(t, e.cs, "reset_demo", map[string]any{})
	if !env.OK {
		t.Fatalf("reset: %+v", env.Error)
	}
	if got := e.snapshot(); got != fresh {
		t.Fatalf("after reset:\n%s\nwant:\n%s", got, fresh)
	}
	if e.id(numA) != idA {
		t.Fatal("customer id changed after reset")
	}
	if s := settingsOf(t, e.cs, idA); s["send_money"] || s["cash_out"] || s["mobile_recharge"] {
		t.Fatalf("settings %v", s)
	}
}
