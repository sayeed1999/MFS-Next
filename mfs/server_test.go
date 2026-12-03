package main

import (
	"context"
	"database/sql"
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"sort"
	"testing"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/sayeed1999/mfs-next/mfs/seed"
)

// newTestServer opens a fresh SQLite file, applies migrations, seeds demo data, and serves the app.
func newTestServer(t *testing.T) *httptest.Server {
	t.Helper()
	srv, _ := newTestEnv(t, io.Discard)
	return srv
}

// newTestEnv is newTestServer that also returns the database and writes logs to logOut.
func newTestEnv(t *testing.T, logOut io.Writer) (*httptest.Server, *sql.DB) {
	t.Helper()
	ctx := context.Background()
	db, err := openDB(ctx, "file:"+filepath.Join(t.TempDir(), "mfs.db"))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = db.Close() })
	if err := migrateUp(db); err != nil {
		t.Fatal(err)
	}
	if err := seed.SeedIfEmpty(ctx, db, seed.ModeDemo); err != nil {
		t.Fatal(err)
	}
	log := slog.New(slog.NewJSONHandler(logOut, nil))
	srv := httptest.NewServer(newServer(db, log))
	t.Cleanup(srv.Close)
	return srv, db
}

func connect(t *testing.T, srv *httptest.Server) *mcp.ClientSession {
	t.Helper()
	client := mcp.NewClient(&mcp.Implementation{Name: "test", Version: "0"}, nil)
	cs, err := client.Connect(context.Background(), &mcp.StreamableClientTransport{Endpoint: srv.URL + "/mcp"}, nil)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = cs.Close() })
	return cs
}

type envelope struct {
	OK    bool            `json:"ok"`
	Data  json.RawMessage `json:"data"`
	Error *struct {
		Code    string `json:"code"`
		Details []any  `json:"details"`
	} `json:"error"`
}

func call(t *testing.T, cs *mcp.ClientSession, name string, args map[string]any) (envelope, *mcp.CallToolResult) {
	t.Helper()
	res, err := cs.CallTool(context.Background(), &mcp.CallToolParams{Name: name, Arguments: args})
	if err != nil {
		t.Fatalf("%s: %v", name, err)
	}
	raw, err := json.Marshal(res.StructuredContent)
	if err != nil {
		t.Fatal(err)
	}
	var env envelope
	if err := json.Unmarshal(raw, &env); err != nil {
		t.Fatal(err)
	}
	if env.OK == res.IsError {
		t.Fatalf("%s: ok=%v but isError=%v", name, env.OK, res.IsError)
	}
	return env, res
}

func TestHealth(t *testing.T) {
	srv := newTestServer(t)
	resp, err := http.Get(srv.URL + "/health")
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = resp.Body.Close() }()
	body, _ := io.ReadAll(resp.Body)
	if resp.StatusCode != http.StatusOK || string(body) != "{\"status\":\"ok\"}\n" {
		t.Fatalf("health = %d %q", resp.StatusCode, body)
	}
	if resp.Header.Get("X-Request-ID") == "" {
		t.Fatal("missing X-Request-ID")
	}
}

func TestUnknownRouteUsesErrorFormat(t *testing.T) {
	srv := newTestServer(t)
	resp, err := http.Get(srv.URL + "/nope")
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = resp.Body.Close() }()
	var body struct {
		Error struct {
			Code string `json:"code"`
		} `json:"error"`
	}
	_ = json.NewDecoder(resp.Body).Decode(&body)
	if resp.StatusCode != http.StatusNotFound || body.Error.Code != "NOT_FOUND" {
		t.Fatalf("got %d %q", resp.StatusCode, body.Error.Code)
	}
}

func TestListsExactlyNineTools(t *testing.T) {
	cs := connect(t, newTestServer(t))
	res, err := cs.ListTools(context.Background(), nil)
	if err != nil {
		t.Fatal(err)
	}
	var names []string
	for _, tool := range res.Tools {
		names = append(names, tool.Name)
	}
	sort.Strings(names)
	want := []string{
		"execute_transaction", "find_accounts", "get_customer", "get_settings", "get_transactions",
		"list_accounts", "quote", "reset_demo", "set_auto_approve",
	}
	if len(names) != len(want) {
		t.Fatalf("tools = %v", names)
	}
	for i := range want {
		if names[i] != want[i] {
			t.Fatalf("tools = %v", names)
		}
	}
}

func TestListAccounts(t *testing.T) {
	cs := connect(t, newTestServer(t))
	env, _ := call(t, cs, "list_accounts", map[string]any{})
	var data struct {
		Customers []struct {
			ID      string `json:"id"`
			DemoPin string `json:"demo_pin"`
		} `json:"customers"`
		Agents []struct {
			ID string `json:"id"`
		} `json:"agents"`
	}
	if err := json.Unmarshal(env.Data, &data); err != nil {
		t.Fatal(err)
	}
	if len(data.Customers) != 20 || len(data.Agents) != 3 {
		t.Fatalf("customers=%d agents=%d", len(data.Customers), len(data.Agents))
	}
	for _, c := range data.Customers {
		if c.DemoPin != "12345" {
			t.Fatalf("customer %s demo_pin %q", c.ID, c.DemoPin)
		}
	}
}

type findData struct {
	Kind        string  `json:"kind"`
	NumberValid bool    `json:"number_valid"`
	Operator    *string `json:"operator"`
	Matches     []struct {
		Name string `json:"name"`
		Type string `json:"type"`
	} `json:"matches"`
}

func find(t *testing.T, cs *mcp.ClientSession, q string) findData {
	t.Helper()
	env, _ := call(t, cs, "find_accounts", map[string]any{"query": q})
	if !env.OK {
		t.Fatalf("find %q failed: %+v", q, env.Error)
	}
	var d findData
	if err := json.Unmarshal(env.Data, &d); err != nil {
		t.Fatal(err)
	}
	if d.Matches == nil {
		t.Fatalf("find %q: matches must be [] not null", q)
	}
	return d
}

func TestFindAccounts(t *testing.T) {
	cs := connect(t, newTestServer(t))

	d := find(t, cs, "rafiq")
	if d.Kind != "name" || len(d.Matches) != 2 || d.Matches[0].Type != "customer" || d.Matches[1].Type != "customer" {
		t.Fatalf("rafiq: %+v", d)
	}

	d = find(t, cs, "01812-345678")
	if d.Kind != "number" || !d.NumberValid || d.Operator == nil || *d.Operator != "Robi/Airtel" || len(d.Matches) != 1 {
		t.Fatalf("01812-345678: %+v", d)
	}

	d = find(t, cs, "0121234567")
	if d.NumberValid || len(d.Matches) != 0 {
		t.Fatalf("0121234567: %+v", d)
	}

	d = find(t, cs, "01755000111")
	if len(d.Matches) != 1 || d.Matches[0].Type != "agent" {
		t.Fatalf("01755000111: %+v", d)
	}

	d = find(t, cs, "+88 01812 345678")
	if len(d.Matches) != 1 {
		t.Fatalf("+88: %+v", d)
	}

	env, _ := call(t, cs, "find_accounts", map[string]any{"query": "   "})
	if env.OK || env.Error.Code != "VALIDATION_ERROR" {
		t.Fatalf("empty query: %+v", env)
	}
}

func customerID(t *testing.T, cs *mcp.ClientSession, number string) string {
	t.Helper()
	env, _ := call(t, cs, "find_accounts", map[string]any{"query": number})
	var d struct {
		Matches []struct {
			ID string `json:"id"`
		} `json:"matches"`
	}
	if err := json.Unmarshal(env.Data, &d); err != nil || len(d.Matches) != 1 {
		t.Fatalf("lookup %s: %v %s", number, err, env.Data)
	}
	return d.Matches[0].ID
}

func TestGetTransactions(t *testing.T) {
	cs := connect(t, newTestServer(t))
	id := customerID(t, cs, "01812345678") // Rafiq Ahmed, 4 transactions

	env, _ := call(t, cs, "get_transactions", map[string]any{"customer_id": id, "limit": 3})
	var d struct {
		Items []struct {
			Code      string `json:"transaction_code"`
			Direction string `json:"direction"`
			CreatedAt string `json:"created_at"`
		} `json:"items"`
	}
	if err := json.Unmarshal(env.Data, &d); err != nil {
		t.Fatal(err)
	}
	if len(d.Items) != 3 {
		t.Fatalf("items = %d", len(d.Items))
	}
	for i := 1; i < len(d.Items); i++ {
		if d.Items[i-1].CreatedAt < d.Items[i].CreatedAt {
			t.Fatalf("not newest first: %+v", d.Items)
		}
	}
	if got := d.Items[0].CreatedAt; len(got) < 6 || got[len(got)-6:] != "+06:00" {
		t.Fatalf("created_at %q not Asia/Dhaka", got)
	}

	env, _ = call(t, cs, "get_transactions", map[string]any{"customer_id": id, "limit": 11})
	if env.OK || env.Error.Code != "VALIDATION_ERROR" {
		t.Fatalf("limit 11: %+v", env)
	}
}

func TestGetCustomerAndSettings(t *testing.T) {
	cs := connect(t, newTestServer(t))

	env, res := call(t, cs, "get_customer", map[string]any{"customer_id": "00000000-0000-7000-8000-000000000000"})
	if env.OK || env.Error.Code != "CUSTOMER_NOT_FOUND" || !res.IsError || env.Error.Details == nil {
		t.Fatalf("unknown id: %+v", env)
	}

	id := customerID(t, cs, "01711234567")
	env, _ = call(t, cs, "get_customer", map[string]any{"customer_id": id})
	if !env.OK {
		t.Fatalf("get_customer: %+v", env.Error)
	}

	env, _ = call(t, cs, "get_settings", map[string]any{"customer_id": id})
	var settings struct {
		AutoApprove map[string]bool `json:"auto_approve"`
	}
	if err := json.Unmarshal(env.Data, &settings); err != nil || !env.OK || len(settings.AutoApprove) != 3 {
		t.Fatalf("get_settings: %s", env.Data)
	}
	for action, on := range settings.AutoApprove {
		if on {
			t.Fatalf("get_settings: %s on", action)
		}
	}

	env, _ = call(t, cs, "get_customer", map[string]any{"customer_id": id, "extra": 1})
	if env.OK || env.Error.Code != "VALIDATION_ERROR" {
		t.Fatalf("unknown arg: %+v", env)
	}
}

func TestUnregisteredToolIsMCPError(t *testing.T) {
	cs := connect(t, newTestServer(t))
	res, err := cs.CallTool(context.Background(), &mcp.CallToolParams{Name: "transfer_all", Arguments: map[string]any{}})
	if err == nil {
		t.Fatalf("want MCP error, got result %+v", res)
	}
}
