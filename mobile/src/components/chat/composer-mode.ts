// Copied from web/src/components/chat/composer-mode.ts; contracts/api.md is the source of truth.
import type { ChatState, Progress } from "@/lib/api/types";

/** What the message box asks for at this point of the chat (design screens 05, 06, 07, 12, 14, 21, 22). */
export interface ComposerMode {
  label: string;
  placeholder: string;
  /** Shown before the input, e.g. "৳" for amounts. */
  prefix?: string;
  numeric?: boolean;
  hint?: string;
}

// Amount limits in whole taka (contracts/api.md, MFS MCP tools).
const LIMITS: Record<Progress["action"], string> = {
  send_money: "৳10 to ৳25,000",
  cash_out: "৳50 to ৳25,000",
  mobile_recharge: "৳20 to ৳1,000",
};

const AMOUNT_EXAMPLE: Record<Progress["action"], string> = {
  send_money: "250",
  cash_out: "300",
  mobile_recharge: "150",
};

export const WELCOME_MODE: ComposerMode = { label: "Message", placeholder: "Ask in your own words" };
export const CHAT_MODE: ComposerMode = { label: "Message", placeholder: "Type a message" };

/** The mode for the step the last reply is asking about. Free typing always works; this only labels the box. */
export function composerMode(state: ChatState, progress: Progress | null): ComposerMode {
  if (state === "awaiting_confirmation" || state === "awaiting_switch") {
    return { label: "Message", placeholder: "Or type “yes” or “no”" };
  }
  const step = progress?.steps.find((s) => !s.done);
  if (!progress || !step) return CHAT_MODE;
  switch (step.key) {
    case "receiver":
      return {
        label: "Receiver name or number",
        placeholder: state === "awaiting_choice" ? "Or type a number, e.g. 01812345678" : "e.g. Tania or 01612345679",
        hint: "Press Enter to send",
      };
    case "agent_number":
      return {
        label: "Agent number",
        placeholder: "Or type an agent number, e.g. 01755000111",
        numeric: true,
        hint: "Press Enter to send",
      };
    case "phone_number":
      return {
        label: "Phone number",
        placeholder: "e.g. 01711234567",
        numeric: true,
        hint: "Press Enter to send",
      };
    case "amount":
      return {
        label: "Amount in taka",
        placeholder: `Or type an amount, e.g. ${AMOUNT_EXAMPLE[progress.action]}`,
        prefix: "৳",
        numeric: true,
        hint: `Whole taka, ${LIMITS[progress.action]} · Enter to send`,
      };
    default:
      return CHAT_MODE;
  }
}
