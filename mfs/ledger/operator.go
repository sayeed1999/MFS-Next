package ledger

import "strings"

// Operators by the first 3 digits (docs/architecture.md section 8, R-08).
var operatorByPrefix = map[string]string{
	"017": "Grameenphone",
	"013": "Grameenphone",
	"019": "Banglalink",
	"014": "Banglalink",
	"018": "Robi/Airtel",
	"016": "Robi/Airtel",
	"015": "Teletalk",
}

// OperatorFor returns the operator of a valid number, or false when the prefix is unknown.
func OperatorFor(number string) (string, bool) {
	if len(number) < 3 {
		return "", false
	}
	op, ok := operatorByPrefix[number[:3]]
	return op, ok
}

// NormalizeNumber removes spaces, hyphens and a leading +88.
// It reports whether the rest is digits only (a number lookup in find_accounts).
func NormalizeNumber(query string) (string, bool) {
	s := strings.NewReplacer(" ", "", "-", "").Replace(strings.TrimSpace(query))
	s = strings.TrimPrefix(s, "+88")
	if s == "" {
		return s, false
	}
	for _, r := range s {
		if r < '0' || r > '9' {
			return s, false
		}
	}
	return s, true
}

// ValidNumber reports whether number is 11 digits starting 01.
func ValidNumber(number string) bool {
	if len(number) != 11 || !strings.HasPrefix(number, "01") {
		return false
	}
	_, digits := NormalizeNumber(number)
	return digits
}

// nameMatches reports whether query equals the full name or one word of it, case-insensitively.
func nameMatches(name, query string) bool {
	q := strings.Join(strings.Fields(query), " ")
	if strings.EqualFold(strings.Join(strings.Fields(name), " "), q) {
		return true
	}
	for _, word := range strings.Fields(name) {
		if strings.EqualFold(word, q) {
			return true
		}
	}
	return false
}
