# API Contract
- Base URL: `http://localhost:8001` under Compose (host 8001 -> container 8000); `http://localhost:8000` when the assistant runs outside Compose (`uv run uvicorn`). Service `assistant/`. The web calls only this service.
- Changed: 2026-12-03 T-06 host ports (8000 and 3000 are taken on the dev host). Paths and shapes unchanged.
- Phone app (R-11): calls the same endpoints with the same shapes. Base URL from `EXPO_PUBLIC_API_URL`: `http://10.0.2.2:8001` on the Android emulator, `http://<host LAN IP>:8001` on a phone on the same Wi-Fi. Native requests send no CORS preflight, so `CORS_ORIGINS` does not apply to it.
- Changed: 2026-12-05 R-11 phone app clients. No endpoint, field or error changed.
- Auth: none (prototype). The caller names the customer with `customer_id`.
- Content type: application/json
- Naming: snake_case
- Version: v1
- Money: integer poisha everywhere (`*_poisha`; 1tk = 100 poisha). Times: ISO-8601 with offset, Asia/Dhaka.
- Second part of this file: the MFS MCP tools that `assistant/` calls on `mfs/`.

## Error format (all errors)
{ "error": { "code": "STRING_CODE", "message": "human text", "details": [] } }

## Common errors
- 400 VALIDATION_ERROR: request breaks the contract
- 404 NOT_FOUND: unknown route
- 500 INTERNAL_ERROR
- 503 MFS_UNAVAILABLE: the MFS MCP server did not answer within 5 s

## GET /health
- Auth: none
- Success: 200 { "status": "ok" }

## Shared shapes
- Customer: { "customer_id": "string", "name": "string", "number": "string (11 digits)", "balance_poisha": 0 }
- Settings: { "auto_approve": { "send_money": false, "cash_out": false, "mobile_recharge": false } }
- Transaction item: { "transaction_code": "TX7K29QF4M", "kind": "send_money | cash_out | mobile_recharge", "direction": "in | out", "counterparty_name": "string | null", "counterparty_number": "string", "operator": "string | null", "amount_poisha": 0, "fee_poisha": 0, "auto_approved": false, "created_at": "string" }
- ChatReply (every chat endpoint returns it):
```
{
  "conversation_id": "string",
  "state": "idle | collecting | awaiting_choice | awaiting_confirmation | awaiting_switch | awaiting_pin",
  "input_mode": "text | pin",
  "balance_poisha": 0,
  "messages": [ { "id": "string", "text": "string", "card": Card | null } ],
  "suggestions": ["string"],
  "progress": null | { "action": "send_money | cash_out | mobile_recharge",
                       "steps": [ { "key": "receiver | agent_number | phone_number | amount | confirm", "label": "string", "done": true } ] }
}
```
- `suggestions`: 0 to 4 reply chips; tapping one sends its text as a message. Amount chips appear only while the amount is asked; free typing always works.
- Card, one of (`type` decides the shape):
  - `help`: { "type": "help", "actions": [ { "action": "string", "label": "string", "example": "string" } ] } (R-03)
  - `balance`: { "type": "balance", "balance_poisha": 0, "checked_at": "string" } (R-09)
  - `transactions`: { "type": "transactions", "items": [Transaction item], "requested": 0, "capped": false } (R-09)
  - `matches`: { "type": "matches", "items": [ { "customer_id": "string", "name": "string", "number": "string" } ] } (R-04)
  - `no_account`: { "type": "no_account", "query": "string" } (R-06)
  - `summary`: { "type": "summary", "action": "string", "counterparty": { "name": "string | null", "number": "string", "operator": "string | null" }, "amount_poisha": 0, "fee_poisha": 0, "total_poisha": 0, "balance_after_poisha": 0, "confirm_skipped": false } (R-05, R-10)
  - `pin_request`: { "type": "pin_request", "tries_left": 3 } (R-05)
  - `processing`: { "type": "processing", "steps": [ { "label": "Verifying PIN", "status": "done | failed" } ] } (R-05)
  - `receipt`: { "type": "receipt", "transaction_code": "string", "action": "string", "counterparty": { "name": "string | null", "number": "string", "operator": "string | null" }, "amount_poisha": 0, "fee_poisha": 0, "balance_after_poisha": 0, "created_at": "string", "auto_approved": false } (R-05, R-10)
  - `cancelled`: { "type": "cancelled", "action": "string", "reason": "user | invalid_details | pin_tries | switched | failed" } (R-03, R-04, R-05)

## Customers

### GET /v1/customers
- R-IDs: R-01, R-02
- Auth: none
- Success: 200
  { "customers": [ Customer + { "demo_pin": "12345" } ], "agents": [ { "agent_id": "string", "name": "string", "number": "string" } ] }
- Order: customers by name, agents by name. 20 customers, 3 agents after a fresh start.
- Errors: 503 MFS_UNAVAILABLE

### GET /v1/customers/{customer_id}
- R-IDs: R-02, R-09
- Auth: none
- Success: 200 Customer
- Errors: 404 CUSTOMER_NOT_FOUND

### GET /v1/customers/{customer_id}/settings
- R-IDs: R-10
- Auth: none
- Success: 200 Settings (all false for a new customer)
- Errors: 404 CUSTOMER_NOT_FOUND

### PUT /v1/customers/{customer_id}/settings/auto-approve/{action}
- R-IDs: R-10
- Auth: none
- Path: action: `send_money | cash_out | mobile_recharge`
- Request body:
  - enabled: boolean, required
  - consent: boolean, optional; must be true when enabled is true (the user agreed on screen 17)
- Success: 200 Settings
- Errors:
  - 400 CONSENT_REQUIRED: enabled is true and consent is not true
  - 400 VALIDATION_ERROR: unknown action or missing enabled
  - 404 CUSTOMER_NOT_FOUND

### POST /v1/demo/reset
- R-IDs: R-01
- Auth: none
- Request body: none
- Success: 200 { "status": "reset" }. Every account, transaction, and setting returns to the fresh-start seed. All open conversations are discarded.
- Errors: 503 MFS_UNAVAILABLE

## Conversations

### POST /v1/conversations
- R-IDs: R-02
- Auth: none
- Request body:
  - customer_id: string, required, an existing customer
- Success: 201 ChatReply with `state` idle, `messages` [] and the customer's balance. The web shows the welcome screen (design 02). Switching customer = create a new conversation; the old one's unfinished action is dropped and never resumed.
- Errors:
  - 404 CUSTOMER_NOT_FOUND
  - 400 VALIDATION_ERROR

### POST /v1/conversations/{conversation_id}/messages
- R-IDs: R-03, R-04, R-05, R-06, R-07, R-08, R-09, R-10
- Auth: none
- Request body:
  - text: string, required, 1 to 500 characters after trimming
- Success: 200 ChatReply. Behaviour is defined in `contracts/ai.md`.
- Errors:
  - 404 CONVERSATION_NOT_FOUND (also after a demo reset)
  - 400 VALIDATION_ERROR: empty or too long text
  - 503 AI_PROVIDER_TIMEOUT, 502 AI_PROVIDER_ERROR, 503 MFS_UNAVAILABLE (conversation state is left unchanged)

### POST /v1/conversations/{conversation_id}/pin
- R-IDs: R-05, R-06, R-07, R-08, R-10
- Auth: none
- Request body:
  - pin: string, required, exactly 5 digits. Never logged, never sent to the LLM.
- Success: 200 ChatReply:
  - correct PIN: a `processing` card (3 steps done) and a `receipt` card; state idle.
  - wrong PIN, tries left: message "That PIN is wrong." with `pin_request` (tries_left 2 or 1); state awaiting_pin.
  - 3rd wrong PIN: `cancelled` (reason pin_tries); nothing moves; state idle.
  - transaction refused by MFS (for example INSUFFICIENT_BALANCE because the balance changed): `processing` with the failed step and a message naming the reason; `cancelled` (reason failed); nothing moves.
- Errors:
  - 404 CONVERSATION_NOT_FOUND
  - 409 NO_PENDING_PIN: state is not awaiting_pin
  - 400 VALIDATION_ERROR: not 5 digits (does not use a try)
  - 503 MFS_UNAVAILABLE

# MFS MCP tools (`mfs/` server, `assistant/mcp-client/` caller)
- Transport: MCP streamable HTTP at `http://mfs:8080/mcp`. Not published outside Compose. No auth (prototype).
- Every tool returns JSON structured content. Success: `{ "ok": true, "data": {...} }`. Failure: `{ "ok": false, "error": { "code": "...", "message": "...", "details": [] } }` with `isError` true.
- Only these 9 tools exist. The client refuses any other name (`TOOL_NOT_ALLOWED`) before sending. The LLM never calls these directly (`contracts/ai.md`).
- Amount limits (whole taka; checked by `quote` and `execute_transaction`): send_money 10 to 25,000; cash_out 50 to 25,000; mobile_recharge 20 to 1,000.

### list_accounts
- R-IDs: R-01, R-02
- Args: none
- Data: { "customers": [ { "id", "name", "number", "balance_poisha", "demo_pin" } ], "agents": [ { "id", "name", "number" } ] }

### get_customer
- R-IDs: R-02, R-09
- Args: customer_id: string, required
- Data: { "id", "name", "number", "balance_poisha" }
- Errors: CUSTOMER_NOT_FOUND

### find_accounts
- R-IDs: R-04, R-06, R-07, R-08
- Args: query: string, required, 1 to 60 chars
- Rules: digits-only after removing spaces, hyphens and a leading `+88` -> number lookup; otherwise name lookup. Name match is case-insensitive: the query equals the full name or one word of it ("rafiq" matches Rafiq Ahmed and Rafiq Hasan).
- Data: { "kind": "name | number", "number_valid": true, "operator": "string | null", "matches": [ { "id", "name", "number", "type": "customer | agent" } ] }
  - `number_valid`: 11 digits starting 01 (true for name lookups). `operator`: from the prefix table in `docs/architecture.md` section 8, null when unknown or a name.
- Errors: VALIDATION_ERROR (empty query)

### get_transactions
- R-IDs: R-09
- Args: customer_id: string, required; limit: integer, required, 1 to 10
- Data: { "items": [Transaction item] } newest first; `direction` is from this customer's view.
- Errors: CUSTOMER_NOT_FOUND, VALIDATION_ERROR

### get_settings
- R-IDs: R-10
- Args: customer_id: string, required
- Data: Settings
- Errors: CUSTOMER_NOT_FOUND

### set_auto_approve
- R-IDs: R-10
- Args: customer_id: string, required; action: `send_money | cash_out | mobile_recharge`, required; enabled: boolean, required
- Data: Settings
- Errors: CUSTOMER_NOT_FOUND, VALIDATION_ERROR

### quote
- R-IDs: R-04, R-05, R-07
- Args: customer_id: string, required; action: `send_money | cash_out | mobile_recharge`, required; amount_poisha: integer, required, multiple of 100
- Data: { "fee_poisha", "total_poisha", "balance_poisha", "balance_after_poisha", "sufficient": true }
- Errors: CUSTOMER_NOT_FOUND; AMOUNT_OUT_OF_RANGE (details: [{ "min_poisha", "max_poisha" }]); VALIDATION_ERROR (not whole taka)

### execute_transaction
- R-IDs: R-05, R-06, R-07, R-08, R-10
- Args: customer_id: string, required; action: `send_money | cash_out | mobile_recharge`, required; amount_poisha: integer, required; counterparty_number: string, required (receiver, agent, or phone); pin: string, required; idempotency_key: string, required (UUID); auto_approved: boolean, required
- Order inside one SQLite transaction: verify PIN -> re-check limits, counterparty, and balance -> move money -> insert Transaction. Logs each step.
  - send_money: sender -amount; receiver customer +amount; fee 0.
  - cash_out: customer -(amount+fee); agent +amount.
  - mobile_recharge: customer -amount; nobody is credited (even when the number is a demo customer's).
- Data: { "steps": [ { "label": "Verifying PIN", "status": "done" }, { "label": "Processing payment", "status": "done" }, { "label": "Payment processed", "status": "done" } ], "receipt": Receipt fields of the `receipt` card }
- Same idempotency_key again: the first result is returned; money moves once.
- Errors (nothing moves; details: [{ "steps": [...] }] with the failed step):
  - PIN_INCORRECT, INSUFFICIENT_BALANCE, RECEIVER_NOT_FOUND (no customer with that number, or an agent number), SELF_TRANSFER, AGENT_NOT_FOUND, NOT_AN_AGENT (a customer number for cash out), INVALID_PHONE, AMOUNT_OUT_OF_RANGE, CUSTOMER_NOT_FOUND

### reset_demo
- R-IDs: R-01
- Args: none
- Data: { "status": "reset" }. Deletes every row and re-runs the demo seed in one transaction.
