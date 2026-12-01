package seed

import "time"

// demoPIN is shown on screen for every demo customer (prototype limit, architecture section 12).
const demoPIN = "12345"

// startBalancePoisha is every customer's balance before the seeded history (R-01: 500tk).
const startBalancePoisha = 50000

type demoAccount struct {
	name   string
	number string
}

// demoCustomers are the 20 customers on design screen 01, in screen order.
var demoCustomers = []demoAccount{
	{"Nadia Akter", "01711234567"},
	{"Rafiq Ahmed", "01812345678"},
	{"Rafiq Hasan", "01912345670"},
	{"Tania Rahman", "01612345679"},
	{"Sumi Das", "01512345670"},
	{"Kamal Hossain", "01313456789"},
	{"Farhana Islam", "01414567890"},
	{"Arif Chowdhury", "01715678901"},
	{"Mitu Sarker", "01816789012"},
	{"Jahid Hasan", "01917890123"},
	{"Sadia Noor", "01618901234"},
	{"Imran Khan", "01319012345"},
	{"Ruma Begum", "01410123456"},
	{"Tanvir Alam", "01511234560"},
	{"Nusrat Jahan", "01712345601"},
	{"Shakil Ahmed", "01813456702"},
	{"Laila Parvin", "01914567803"},
	{"Masud Rana", "01615678904"},
	{"Priya Saha", "01316789005"},
	{"Habib Mia", "01417890106"},
}

// demoAgents are the 3 cash-out points on design screen 01.
var demoAgents = []demoAccount{
	{"Mirpur Telecom", "01755000111"},
	{"Dhanmondi Store", "01855000222"},
	{"Uttara Point", "01955000333"},
}

const (
	kindSend     = "send_money"
	kindCashOut  = "cash_out"
	kindRecharge = "mobile_recharge"
)

const day = 24 * time.Hour

// demoTx is one past transaction. from and to are indexes into demoCustomers
// (to is an agent index for cash_out). phone is used for mobile_recharge only.
type demoTx struct {
	ago   time.Duration // before the seed run; under 14 days
	kind  string
	from  int
	to    int
	phone string
	taka  int64
}

// demoHistory: every customer appears 2 to 4 times. Applied oldest first.
var demoHistory = []demoTx{
	{ago: 13*day + 5*time.Hour, kind: kindSend, from: 0, to: 1, taka: 200},
	{ago: 12*day + 9*time.Hour, kind: kindRecharge, from: 1, phone: "01812345678", taka: 50},
	{ago: 12*day + 2*time.Hour, kind: kindCashOut, from: 2, to: 0, taka: 100},
	{ago: 11*day + 7*time.Hour, kind: kindSend, from: 3, to: 4, taka: 150},
	{ago: 11*day + 1*time.Hour, kind: kindRecharge, from: 4, phone: "01712345601", taka: 30},
	{ago: 10*day + 8*time.Hour, kind: kindCashOut, from: 5, to: 1, taka: 250},
	{ago: 10*day + 3*time.Hour, kind: kindSend, from: 6, to: 7, taka: 120},
	{ago: 10*day + 1*time.Hour, kind: kindCashOut, from: 11, to: 2, taka: 200},
	{ago: 9*day + 6*time.Hour, kind: kindRecharge, from: 7, phone: "01715678901", taka: 100},
	{ago: 9*day + 4*time.Hour, kind: kindSend, from: 8, to: 9, taka: 80},
	{ago: 9*day + 2*time.Hour, kind: kindRecharge, from: 2, phone: "01912345670", taka: 100},
	{ago: 8*day + 7*time.Hour, kind: kindCashOut, from: 9, to: 2, taka: 300},
	{ago: 8*day + 3*time.Hour, kind: kindRecharge, from: 10, phone: "01618901234", taka: 50},
	{ago: 7*day + 6*time.Hour, kind: kindSend, from: 11, to: 12, taka: 60},
	{ago: 7*day + 2*time.Hour, kind: kindCashOut, from: 12, to: 0, taka: 50},
	{ago: 6*day + 9*time.Hour, kind: kindSend, from: 13, to: 14, taka: 250},
	{ago: 6*day + 5*time.Hour, kind: kindRecharge, from: 14, phone: "01712345601", taka: 20},
	{ago: 6*day + 1*time.Hour, kind: kindSend, from: 15, to: 18, taka: 110},
	{ago: 5*day + 8*time.Hour, kind: kindCashOut, from: 15, to: 1, taka: 120},
	{ago: 5*day + 3*time.Hour, kind: kindSend, from: 16, to: 17, taka: 90},
	{ago: 4*day + 7*time.Hour, kind: kindRecharge, from: 17, phone: "01556789012", taka: 40},
	{ago: 4*day + 2*time.Hour, kind: kindSend, from: 18, to: 19, taka: 70},
	{ago: 3*day + 6*time.Hour, kind: kindCashOut, from: 19, to: 2, taka: 200},
	{ago: 3*day + 2*time.Hour, kind: kindSend, from: 1, to: 2, taka: 100},
	{ago: 2*day + 8*time.Hour, kind: kindRecharge, from: 5, phone: "01419876543", taka: 50},
	{ago: 2*day + 4*time.Hour, kind: kindCashOut, from: 0, to: 1, taka: 150},
	{ago: 2*day + 1*time.Hour, kind: kindRecharge, from: 8, phone: "01816789012", taka: 25},
	{ago: 1*day + 9*time.Hour, kind: kindSend, from: 10, to: 3, taka: 45},
	{ago: 1*day + 6*time.Hour, kind: kindCashOut, from: 16, to: 0, taka: 80},
	{ago: 1*day + 3*time.Hour, kind: kindSend, from: 19, to: 0, taka: 35},
	{ago: 1*day + 1*time.Hour, kind: kindSend, from: 7, to: 1, taka: 75},
	{ago: 7 * time.Hour, kind: kindRecharge, from: 13, phone: "01511234560", taka: 30},
	{ago: 3 * time.Hour, kind: kindRecharge, from: 6, phone: "01414567890", taka: 60},
}
