import type { PinRequestCard as PinRequestCardData } from "@/lib/api/types";
import type { CardProps } from "./types";

export function triesText(n: number): string {
  return n === 1 ? "1 try left" : `${n} tries left`;
}

/** The chat side of a PIN request; the PIN itself is typed in the PIN sheet, never in the chat. */
export function PinRequestCard({ card, text }: CardProps<PinRequestCardData>) {
  const wrong = card.tries_left < 3;
  return (
    <div className="max-w-[80%] rounded-2xl rounded-bl-md bg-white px-3.5 py-2.5 text-[14px] leading-snug shadow-sm ring-1 ring-black/5 dark:bg-[#1F1824] dark:ring-white/10">
      <span
        className={`mb-1 inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
          wrong
            ? "bg-red-50 text-red-700 dark:bg-red-500/10 dark:text-red-300"
            : "bg-bk-50 text-bk-600 dark:bg-bk-500/15 dark:text-bk-200"
        }`}
      >
        <svg viewBox="0 0 24 24" className="h-3 w-3" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <rect x="4" y="10" width="16" height="11" rx="3" />
          <path d="M8 10V7a4 4 0 0 1 8 0v3" />
        </svg>
        PIN needed &middot; {triesText(card.tries_left)}
      </span>
      <span className="block whitespace-pre-line">{text || "Enter your PIN in the PIN pad to authorise."}</span>
    </div>
  );
}
