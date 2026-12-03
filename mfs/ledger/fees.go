package ledger

// Actions (contracts/api.md, MFS MCP tools).
const (
	ActionSendMoney      = "send_money"
	ActionCashOut        = "cash_out"
	ActionMobileRecharge = "mobile_recharge"
)

// Limit is the allowed amount range of one action, in poisha, inclusive.
type Limit struct {
	MinPoisha int64 `json:"min_poisha"`
	MaxPoisha int64 `json:"max_poisha"`
}

// limits per action (contracts/api.md: send 10 to 25,000tk; cash out 50 to 25,000tk; recharge 20 to 1,000tk).
var limits = map[string]Limit{
	ActionSendMoney:      {MinPoisha: 1000, MaxPoisha: 2500000},
	ActionCashOut:        {MinPoisha: 5000, MaxPoisha: 2500000},
	ActionMobileRecharge: {MinPoisha: 2000, MaxPoisha: 100000},
}

// LimitFor returns the amount limit of action, or false for an unknown action.
func LimitFor(action string) (Limit, bool) {
	l, ok := limits[action]
	return l, ok
}

// Fee returns the fee in poisha (docs/architecture.md section 8):
// cash_out is 1.85% rounded half up, every other action is free.
func Fee(action string, amountPoisha int64) int64 {
	if action != ActionCashOut {
		return 0
	}
	return (amountPoisha*185 + 5000) / 10000
}

// checkAmount returns VALIDATION_ERROR when the amount is not whole taka,
// AMOUNT_OUT_OF_RANGE when it is outside the action's limits.
func checkAmount(action string, amountPoisha int64) *Error {
	if amountPoisha%100 != 0 {
		return validationError("amount_poisha must be whole taka (a multiple of 100).")
	}
	l := limits[action]
	if amountPoisha < l.MinPoisha || amountPoisha > l.MaxPoisha {
		return &Error{
			Code:    CodeAmountOutOfRange,
			Message: "The amount is outside the allowed range for this action.",
			Details: []any{l},
		}
	}
	return nil
}
