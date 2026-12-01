# Schema
- Engine: SQLite (`modernc.org/sqlite`), file `DATABASE_URL` (`file:/data/mfs.db` in Compose). Pragmas: `foreign_keys=ON`, `journal_mode=WAL`, `busy_timeout=5000`; one open connection.
- Target: prototype
- Migrations: golang-migrate, SQLite dialect, `mfs/migrations/` (embedded with `iofs`, package `migrations`). `schema_migrations` is managed by golang-migrate.
- Seed: `go run . seed` (T-02 wires the subcommand to `seed.SeedIfEmpty`), mode `SEED_MODE=demo`. Tests: `go test -race ./...` in `mfs/` (migrate up, down, up; seed twice; reset). `reference` and `off` insert nothing. `reset_demo` calls `seed.Reset` (always demo).
- Service: `mfs/` only. `assistant/` has no database.

## Conventions (all tables)
- Ids: UUIDv7 as `TEXT` (36 chars, lowercase), made in Go with `github.com/google/uuid`. SQLite has no uuid type.
- Timestamps: `TEXT`, UTC, RFC 3339 with milliseconds (`2026-12-02T03:04:05.000Z`), so text order is time order. Default `strftime('%Y-%m-%dT%H:%M:%fZ','now')`; the app also sets them. Contract times (Asia/Dhaka offset) are converted in Go.
- Money: `INTEGER` poisha (1tk = 100 poisha).
- Booleans: `INTEGER NOT NULL DEFAULT 0`, check `IN (0, 1)`.
- Fixed choices: `TEXT` with a check listing the values.

## accounts
- R-IDs: R-01, R-02, R-06, R-07, R-09
- Key: id uuid v7 (in `contracts/api.md` as `id`, `customer_id`, `agent_id`). Seeded accounts get fixed ids, so a stored `customer_id` still works after a demo reset (R-01).
- Columns:
  - id: text, pk
  - type: text, not null, `customer | agent` (check `accounts_type_check`)
  - name: text, not null, `COLLATE NOCASE`, 1-80 chars after trim (check `accounts_name_length_check`)
  - number: text, not null, 11 digits starting `01` (check `accounts_number_format_check`)
  - balance_poisha: integer, not null, default 0, >= 0 (check `accounts_balance_poisha_check`)
  - demo_pin: text, null; exactly 5 digits for a customer, null for an agent (check `accounts_demo_pin_check`). Plaintext on purpose: prototype limit, architecture section 12; mvp hashes with argon2id (section 13).
  - created_at: text timestamp, not null
  - updated_at: text timestamp, not null
- Indexes:
  - accounts_number_key: unique (number) - R-01 unique numbers; serves number lookups
  - accounts_name_key: unique (name COLLATE NOCASE) - R-01 unique names; case-insensitive
- Serves:
  - list_accounts: customers (id, name, number, balance_poisha, demo_pin) and agents (id, name, number), split by `type`, ordered by name
  - get_customer: id, name, number, balance_poisha (where type = customer)
  - find_accounts: matches (id, name, number, type). Number lookup by `accounts_number_key`. Name lookup (full name or one word, case-insensitive) is a scan in Go or SQL over 23 rows; no index needed at prototype size.
  - GET /v1/customers: Customer + demo_pin, agents
  - quote: balance_poisha

## transactions
- R-IDs: R-01, R-05, R-06, R-07, R-08, R-09, R-10
- Key: id uuid v7 (the task spec names UUIDv7; the public id is `code`). Rows are immutable once inserted.
- Columns:
  - id: text, pk
  - code: text, not null, `TX` + 8 of `A-Z0-9` (check `transactions_code_format_check`)
  - kind: text, not null, `send_money | cash_out | mobile_recharge` (check `transactions_kind_check`)
  - account_id: text, not null, fk accounts.id on delete restrict - the customer who pays (owner)
  - counterparty_account_id: text, null, fk accounts.id on delete restrict - receiver customer (send_money) or agent (cash_out); null for mobile_recharge, which credits nobody even when the phone is a demo customer's (R-08). Check `transactions_counterparty_check`: required for send_money and cash_out, null for mobile_recharge, never equal to account_id (R-06 self transfer).
  - counterparty_number: text, not null, 11 digits starting `01` - receiver, agent, or recharged phone, as entered (check `transactions_counterparty_number_format_check`)
  - operator: text, null; `Grameenphone | Banglalink | Robi/Airtel | Teletalk` for mobile_recharge, null otherwise (check `transactions_operator_check`, R-08)
  - amount_poisha: integer, not null, whole taka (multiple of 100), inside the contract limits per kind: send_money 1000-2500000, cash_out 5000-2500000, mobile_recharge 2000-100000 (check `transactions_amount_poisha_check`)
  - fee_poisha: integer, not null, default 0; 0 for send_money and mobile_recharge, `(amount_poisha * 185 + 5000) / 10000` (1.85% rounded half up, integer division) for cash_out (check `transactions_fee_poisha_check`, R-07, architecture section 8)
  - balance_after_poisha: integer, not null, >= 0 - payer balance right after this transaction, so a repeated `idempotency_key` returns the first receipt unchanged (R-05)
  - auto_approved: integer boolean, not null, default 0 (R-10)
  - idempotency_key: text, not null, 1-64 chars (check `transactions_idempotency_key_length_check`), UUID from the assistant's `action_id` (R-05)
  - created_at: text timestamp, not null
  - updated_at: text timestamp, not null
- Indexes:
  - transactions_code_key: unique (code)
  - transactions_idempotency_key_key: unique (idempotency_key) - money moves once (R-05)
  - transactions_account_id_created_at_idx: (account_id, created_at) - fk index; history "out" rows newest first
  - transactions_counterparty_account_id_created_at_idx: (counterparty_account_id, created_at) - fk index; history "in" rows newest first
- Serves:
  - get_transactions / Transaction item: transaction_code = code; kind; amount_poisha; fee_poisha; auto_approved; created_at; operator
    - direction: computed - `out` when account_id = the customer, `in` when counterparty_account_id = the customer
    - counterparty_name: computed - for `out`, accounts.name of counterparty_account_id (null for mobile_recharge); for `in`, accounts.name of account_id
    - counterparty_number: for `out`, counterparty_number; for `in`, accounts.number of account_id
    - query: rows where account_id = ? or counterparty_account_id = ?, order by created_at desc, id desc, limit 1-10
  - execute_transaction / receipt card: transaction_code, action = kind, counterparty (name computed as above, number, operator), amount_poisha, fee_poisha, balance_after_poisha, created_at, auto_approved
  - summary / quote: total_poisha computed = amount_poisha + fee_poisha; balance_after_poisha computed = balance_poisha - total_poisha (not stored before execution)

## auto_approve_settings
- R-IDs: R-10
- Key: id uuid v7 (never in the contract; kept to follow the default key rule).
- A missing row means off, so a new customer has every action off. The seed inserts no rows.
- Columns:
  - id: text, pk
  - account_id: text, not null, fk accounts.id on delete cascade (owned child)
  - action: text, not null, `send_money | cash_out | mobile_recharge` (check `auto_approve_settings_action_check`)
  - enabled: integer boolean, not null, default 0
  - created_at: text timestamp, not null
  - updated_at: text timestamp, not null
- Indexes:
  - auto_approve_settings_account_id_action_key: unique (account_id, action) - one row per customer per action; also the fk index; upsert target for set_auto_approve
- Serves: get_settings, set_auto_approve, GET/PUT /v1/customers/{customer_id}/settings (Settings.auto_approve.send_money | cash_out | mobile_recharge = enabled, false when no row)
- Not held by the database: "only customers have settings" (a trigger would be needed); `mfs` checks `type = customer` before writing (CUSTOMER_NOT_FOUND).

## Decisions (prototype, recorded on the user's behalf)
- D1 Timestamps as RFC 3339 UTC text: SQLite has no timestamptz; fixed-width UTC text keeps order and maps to `string` in sqlc.
- D2 Account names unique case-insensitively across customers and agents (R-01 "unique name"; find_accounts matches case-insensitively). Length limit 1-80 chars chosen; no story gives one.
- D3 Contract amount limits, the cash-out fee formula, and "no fee" for send and recharge are check constraints, so a wrong fee or out-of-range amount can never be stored. Changing a fee or limit needs a new migration.
- D4 `balance_after_poisha` stored on the transaction to replay the first receipt on a repeated idempotency key (R-05).
- D5 Seeded account ids are fixed UUIDv7 values (fixed timestamp, seeded random bits), so ids survive `reset_demo` and restarts.
- D6 Seed balances follow the seeded history (task spec), not the illustrative balances on design screen 01.
- D7 The seed has its own copy of the fee formula and operator prefix table (T-07 owns `mfs/ledger/`); the check constraints keep both in step.
- D8 No list-filter indexes beyond the fk indexes: target prototype, 23 accounts, about 33 transactions.

## Seed facts (SEED_MODE=demo, fresh start or after reset)
- Dates: every transaction is between 3 hours and 14 days before the seed run; codes and account ids are the same on every run (fixed random seed).
- accounts: 23 rows. 20 customers, 3 agents. Every customer demo_pin `12345`; every customer started at 50000 poisha (500tk).
- transactions: 33 rows: 13 send_money, 9 cash_out, 11 mobile_recharge. Every customer has 2 to 4 in their history.
- auto_approve_settings: 0 rows (all off).
- Two Rafiqs: Rafiq Ahmed 01812345678 and Rafiq Hasan 01912345670. Rafiq Ahmed sent Rafiq Hasan 100tk.
- Customer balances (tk): Nadia Akter 01711234567 182.22 (lowest); Rafiq Ahmed 01812345678 625.00 (4 transactions, the most); Rafiq Hasan 01912345670 398.15; Tania Rahman 01612345679 395.00; Sumi Das 01512345670 620.00; Kamal Hossain 01313456789 195.37; Farhana Islam 01414567890 320.00; Arif Chowdhury 01715678901 445.00; Mitu Sarker 01816789012 395.00; Jahid Hasan 01917890123 274.45; Sadia Noor 01618901234 405.00; Imran Khan 01319012345 236.30; Ruma Begum 01410123456 509.07; Tanvir Alam 01511234560 220.00; Nusrat Jahan 01712345601 730.00 (highest); Shakil Ahmed 01813456702 267.78; Laila Parvin 01914567803 328.52; Masud Rana 01615678904 550.00; Priya Saha 01316789005 540.00; Habib Mia 01417890106 331.30.
- Agents (balance tk): Mirpur Telecom 01755000111 230.00; Dhanmondi Store 01855000222 520.00; Uttara Point 01955000333 700.00.
- Edge rows:
  - Kamal Hossain cashed out 250tk at Dhanmondi Store: fee 463 poisha (462.5 rounded half up).
  - Ruma Begum cashed out 50tk (cash-out minimum) at Mirpur Telecom: fee 93 poisha.
  - Nusrat Jahan recharged 20tk (recharge minimum) on her own Grameenphone number.
  - Sumi Das recharged 30tk on Nusrat Jahan's number 01712345601: Nusrat's balance and history do not show it (R-08).
  - Masud Rana recharged 40tk on 01556789012 (Teletalk, not a demo customer).
  - Nadia Akter (182.22tk) cannot send 200tk: INSUFFICIENT_BALANCE demo.
- Not in the seed: auto-approve rows, auto-approved transactions, customers with no history (R-01 requires 2 or more).
