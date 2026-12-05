// Copied from web/src/lib/api/types.ts; contracts/api.md is the source of truth.
// Mirrors contracts/api.md exactly.
export type Action = "send_money" | "cash_out" | "mobile_recharge";

export interface Customer {
  customer_id: string;
  name: string;
  number: string;
  balance_poisha: number;
}
export type DemoCustomer = Customer & { demo_pin: string };
export interface Agent {
  agent_id: string;
  name: string;
  number: string;
}
export interface CustomerList {
  customers: DemoCustomer[];
  agents: Agent[];
}

export interface Settings {
  auto_approve: { send_money: boolean; cash_out: boolean; mobile_recharge: boolean };
}

export interface TransactionItem {
  transaction_code: string;
  kind: Action;
  direction: "in" | "out";
  counterparty_name: string | null;
  counterparty_number: string;
  operator: string | null;
  amount_poisha: number;
  fee_poisha: number;
  auto_approved: boolean;
  created_at: string;
}

export interface Counterparty {
  name: string | null;
  number: string;
  operator: string | null;
}

export interface HelpCard {
  type: "help";
  actions: { action: string; label: string; example: string }[];
}
export interface BalanceCard {
  type: "balance";
  balance_poisha: number;
  checked_at: string;
}
export interface TransactionsCard {
  type: "transactions";
  items: TransactionItem[];
  requested: number;
  capped: boolean;
}
export interface MatchesCard {
  type: "matches";
  items: { customer_id: string; name: string; number: string }[];
}
export interface NoAccountCard {
  type: "no_account";
  query: string;
}
export interface SummaryCard {
  type: "summary";
  action: string;
  counterparty: Counterparty;
  amount_poisha: number;
  fee_poisha: number;
  total_poisha: number;
  balance_after_poisha: number;
  confirm_skipped: boolean;
}
export interface PinRequestCard {
  type: "pin_request";
  tries_left: number;
}
export interface ProcessingCard {
  type: "processing";
  steps: { label: string; status: "done" | "failed" }[];
}
export interface ReceiptCard {
  type: "receipt";
  transaction_code: string;
  action: string;
  counterparty: Counterparty;
  amount_poisha: number;
  fee_poisha: number;
  balance_after_poisha: number;
  created_at: string;
  auto_approved: boolean;
}
export interface CancelledCard {
  type: "cancelled";
  action: string;
  reason: "user" | "invalid_details" | "pin_tries" | "switched" | "failed";
}

export type Card =
  | HelpCard
  | BalanceCard
  | TransactionsCard
  | MatchesCard
  | NoAccountCard
  | SummaryCard
  | PinRequestCard
  | ProcessingCard
  | ReceiptCard
  | CancelledCard;

export type ChatState =
  | "idle"
  | "collecting"
  | "awaiting_choice"
  | "awaiting_confirmation"
  | "awaiting_switch"
  | "awaiting_pin";

export interface ChatMessage {
  id: string;
  text: string;
  card: Card | null;
}

export interface Progress {
  action: Action;
  steps: {
    key: "receiver" | "agent_number" | "phone_number" | "amount" | "confirm";
    label: string;
    done: boolean;
  }[];
}

export interface ChatReply {
  conversation_id: string;
  state: ChatState;
  input_mode: "text" | "pin";
  balance_poisha: number;
  messages: ChatMessage[];
  suggestions: string[];
  progress: Progress | null;
}

export interface ErrorBody {
  error: { code: string; message: string; details?: unknown[] };
}
