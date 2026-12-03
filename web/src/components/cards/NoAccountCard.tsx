import type { NoAccountCard as NoAccountCardData } from "@/lib/api/types";
import type { CardProps } from "./types";

/** Design screen 20: the receiver was not found; nothing was sent. */
export function NoAccountCard({ card, text }: CardProps<NoAccountCardData>) {
  return (
    <div className="max-w-[82%] overflow-hidden rounded-2xl rounded-bl-md bg-white shadow-sm ring-1 ring-amber-200 dark:bg-[#1F1824] dark:ring-amber-500/30">
      <div className="flex items-center gap-2.5 bg-amber-50 px-3.5 py-2.5 dark:bg-amber-500/10">
        <span className="wiggle grid h-8 w-8 shrink-0 place-items-center rounded-full bg-amber-400 text-white">
          <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <circle cx="10" cy="8" r="4" />
            <path d="M3 20a7 7 0 0 1 11-5.7M17 15l4 4M21 15l-4 4" />
          </svg>
        </span>
        <span className="text-[14px] font-semibold text-amber-800 dark:text-amber-200">This receiver has no bkash account</span>
      </div>
      <p className="whitespace-pre-line px-3.5 py-2.5 text-[14px] leading-snug">
        {text || `I couldn't find an account for "${card.query}". Nothing was sent.`}
      </p>
    </div>
  );
}
