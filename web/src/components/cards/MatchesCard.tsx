import type { MatchesCard as MatchesCardData } from "@/lib/api/types";
import { formatNumber, initials } from "@/lib/format";
import type { CardProps } from "./types";

const AVATARS = ["bg-sky-500", "bg-amber-500", "bg-emerald-500", "bg-violet-500"];

/** Design screen 21: one row per matching customer; tapping a row sends that customer's number. */
export function MatchesCard({ card, text, onSend, busy }: CardProps<MatchesCardData>) {
  return (
    <div className="flex w-[84%] flex-col gap-2">
      {text && (
        <div className="whitespace-pre-line rounded-2xl rounded-bl-md bg-white px-3.5 py-2.5 text-[14px] leading-snug shadow-sm ring-1 ring-black/5 dark:bg-[#1F1824] dark:ring-white/10">
          {text}
        </div>
      )}
      <p className="sr-only">Matching customers</p>
      <ul className="flex flex-col gap-2">
        {card.items.map((m, i) => (
          <li key={m.customer_id}>
            <button
              type="button"
              disabled={busy}
              onClick={() => onSend(m.number)}
              aria-label={`${m.name}, ${formatNumber(m.number)}`}
              className="chip rise flex w-full items-center gap-3 rounded-2xl bg-white px-3 py-2.5 text-left shadow-sm ring-1 ring-bk-200 disabled:opacity-60 dark:bg-white/5 dark:ring-bk-500/40"
              style={{ animationDelay: `${0.2 + i * 0.1}s` }}
            >
              <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-full text-xs font-bold text-white ${AVATARS[i % AVATARS.length]}`}>
                {initials(m.name)}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold">{m.name}</span>
                <span className="block text-xs text-slate-500 dark:text-slate-400">{formatNumber(m.number)}</span>
              </span>
              <svg viewBox="0 0 24 24" className="h-4 w-4 text-bk-500" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M9 6l6 6-6 6" />
              </svg>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
