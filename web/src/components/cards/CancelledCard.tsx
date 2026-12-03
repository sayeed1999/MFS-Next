import type { CancelledCard as CancelledCardData } from "@/lib/api/types";
import type { CardProps } from "./types";

const REASONS: Record<CancelledCardData["reason"], string> = {
  user: "You cancelled it.",
  invalid_details: "Cancelled: the details were not valid after several tries.",
  pin_tries: "Cancelled: too many wrong PIN tries.",
  switched: "Cancelled: you switched to something else.",
  failed: "Cancelled: the transaction could not be completed.",
};

const NOTHING_MOVED: Record<string, string> = {
  send_money: "Nothing was sent.",
  cash_out: "No cash was taken out.",
  mobile_recharge: "No recharge was made.",
};

/** Design screen 11: the action was dropped and no money moved. */
export function CancelledCard({ card, text }: CardProps<CancelledCardData>) {
  const reason = REASONS[card.reason] ?? "Cancelled.";
  const nothing = `${NOTHING_MOVED[card.action] ?? "No money moved."} Your balance is unchanged.`;
  return (
    <div className="max-w-[80%] rounded-2xl rounded-bl-md bg-white px-3.5 py-3 text-[14px] leading-snug shadow-sm ring-1 ring-black/5 dark:bg-[#1F1824] dark:ring-white/10">
      <span className="mb-1.5 inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-600 dark:bg-white/10 dark:text-slate-300">
        <svg viewBox="0 0 24 24" className="h-3 w-3" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" aria-hidden="true">
          <path d="M6 6l12 12M18 6L6 18" />
        </svg>
        Cancelled
      </span>
      <span className="block font-medium">{reason}</span>
      {text && <span className="mt-1 block whitespace-pre-line">{text}</span>}
      <span className="mt-1 block font-semibold">{nothing}</span>
    </div>
  );
}
