package mcpserver

import "encoding/json"

// toolDef is a tool's description and input JSON schema.
type toolDef struct {
	description string
	inputSchema json.RawMessage
}

// catalog lists every tool this server can expose, with schemas from contracts/api.md.
var catalog = map[string]toolDef{
	"list_accounts": {
		description: "List every demo customer (with demo PIN) and agent, ordered by name.",
		inputSchema: json.RawMessage(`{"type":"object","properties":{},"additionalProperties":false}`),
	},
	"get_customer": {
		description: "Get one customer's id, name, number and balance in poisha.",
		inputSchema: json.RawMessage(`{"type":"object","properties":{` +
			`"customer_id":{"type":"string","minLength":1}},` +
			`"required":["customer_id"],"additionalProperties":false}`),
	},
	"find_accounts": {
		description: "Find accounts by number (digits, spaces, hyphens, leading +88) or by name (full name or one word, case-insensitive).",
		inputSchema: json.RawMessage(`{"type":"object","properties":{` +
			`"query":{"type":"string","minLength":1,"maxLength":60}},` +
			`"required":["query"],"additionalProperties":false}`),
	},
	"get_transactions": {
		description: "Get a customer's newest transactions, newest first, from the customer's view.",
		inputSchema: json.RawMessage(`{"type":"object","properties":{` +
			`"customer_id":{"type":"string","minLength":1},` +
			`"limit":{"type":"integer","minimum":1,"maximum":10}},` +
			`"required":["customer_id","limit"],"additionalProperties":false}`),
	},
	"get_settings": {
		description: "Get a customer's auto-approve settings per action.",
		inputSchema: json.RawMessage(`{"type":"object","properties":{` +
			`"customer_id":{"type":"string","minLength":1}},` +
			`"required":["customer_id"],"additionalProperties":false}`),
	},
	"set_auto_approve": {
		description: "Turn auto-approve on or off for one money action of a customer; returns the settings.",
		inputSchema: json.RawMessage(`{"type":"object","properties":{` +
			`"customer_id":{"type":"string","minLength":1},` +
			`"action":` + actionSchema + `,` +
			`"enabled":{"type":"boolean"}},` +
			`"required":["customer_id","action","enabled"],"additionalProperties":false}`),
	},
	"quote": {
		description: "Price a money action: fee, total, balance and balance after, in poisha, and whether the balance is sufficient.",
		inputSchema: json.RawMessage(`{"type":"object","properties":{` +
			`"customer_id":{"type":"string","minLength":1},` +
			`"action":` + actionSchema + `,` +
			`"amount_poisha":{"type":"integer","multipleOf":100}},` +
			`"required":["customer_id","action","amount_poisha"],"additionalProperties":false}`),
	},
	"execute_transaction": {
		description: "Move demo money once per idempotency key: verify PIN, check limits, counterparty and balance, move money, return the receipt.",
		inputSchema: json.RawMessage(`{"type":"object","properties":{` +
			`"customer_id":{"type":"string","minLength":1},` +
			`"action":` + actionSchema + `,` +
			`"amount_poisha":{"type":"integer"},` +
			`"counterparty_number":{"type":"string","minLength":1},` +
			`"pin":{"type":"string","minLength":1},` +
			`"idempotency_key":{"type":"string","format":"uuid","minLength":1,"maxLength":64},` +
			`"auto_approved":{"type":"boolean"}},` +
			`"required":["customer_id","action","amount_poisha","counterparty_number","pin","idempotency_key","auto_approved"],` +
			`"additionalProperties":false}`),
	},
	"reset_demo": {
		description: "Delete every row and re-run the demo seed in one transaction.",
		inputSchema: json.RawMessage(`{"type":"object","properties":{},"additionalProperties":false}`),
	},
}

// actionSchema is the money action enum.
const actionSchema = `{"type":"string","enum":["send_money","cash_out","mobile_recharge"]}`
