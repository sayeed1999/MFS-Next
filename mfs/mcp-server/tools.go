package mcpserver

import "encoding/json"

// toolDef is a tool's description and input JSON schema.
type toolDef struct {
	description string
	inputSchema json.RawMessage
}

// catalog lists every tool this server can expose, with schemas from contracts/api.md.
// T-07 adds quote, execute_transaction, set_auto_approve, reset_demo.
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
}
