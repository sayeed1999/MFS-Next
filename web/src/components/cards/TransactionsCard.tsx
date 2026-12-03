import type { ReactNode } from "react";
import type { TransactionItem, TransactionsCard as TransactionsCardData } from "@/lib/api/types";
import { formatNumber, formatShortDateTime } from "@/lib/format";
import { formatMoney } from "@/lib/money";
import type { CardProps } from "./types";

const arrow = (d: string) => (
  <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={d} />
  </svg>
);
const IN_ICON = arrow("M17 7L7 17M7 9v8h8");
const OUT_ICON = arrow("M7 17L17 7M9 7h8v8");
const PHONE_ICON = (
  <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="7" y="3" width="10" height="18" rx="2" />
    <path d="M11 17h2" />
  </svg>
);

function describe(t: TransactionItem): { title: string; icon: ReactNode; tile: string } {
  const who = t.counterparty_name ?? formatNumber(t.counterparty_number);
  if (t.direction === "in") {
    return { title: `Received from ${who}`, icon: IN_ICON, tile: "bg-emerald-100 text-emerald-600 dark:bg-emerald-500/15 dark:text-emerald-300" };
  }
  const outTile = "bg-bk-50 text-bk-600 dark:bg-bk-500/15 dark:text-bk-200";
  if (t.kind === "cash_out") return { title: `Cash out · ${who}`, icon: OUT_ICON, tile: outTile };
  if (t.kind === "mobile_recharge") {
    return {
      title: `Recharge · ${t.operator ?? formatNumber(t.counterparty_number)}`,
      icon: PHONE_ICON,
      tile: "bg-violet-100 text-violet-600 dark:bg-violet-500/15 dark:text-violet-300",
    };
  }
  return { title: `Sent to ${who}`, icon: OUT_ICON, tile: outTile };
}

function newestFirst(items: TransactionItem[]): TransactionItem[] {
  return [...items].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
}

/** Design screen 04: money in green with "+", everything else is money out. */
export function TransactionsCard({ card, text }: CardProps<TransactionsCardData>) {
  const items = newestFirst(card.items);
  return (
    <div className="w-[84%] overflow-hidden rounded-2xl rounded-bl-md bg-white shadow-lg shadow-bk-500/10 ring-1 ring-black/5 dark:bg-[#1F1824] dark:ring-white/10">
      {text && <p className="whitespace-pre-line px-4 pb-2 pt-3 text-[14px]">{text}</p>}
      {items.length === 0 ? (
        <p className="px-4 pb-3 pt-1 text-[13px] text-slate-500 dark:text-slate-400">No transactions yet.</p>
      ) : (
        <ul className="divide-y divide-black/5 dark:divide-white/10">
          {items.map((t, i) => {
            const d = describe(t);
            const incoming = t.direction === "in";
            return (
              <li key={t.transaction_code} className="rise flex items-center gap-3 px-4 py-2.5" style={{ animationDelay: `${0.2 + i * 0.1}s` }}>
                <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-full ${d.tile}`}>{d.icon}</span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[13px] font-semibold">{d.title}</span>
                  <span className="block text-[11px] text-slate-500 dark:text-slate-400">
                    {formatNumber(t.counterparty_number)} &middot; {formatShortDateTime(t.created_at)}
                  </span>
                </span>
                <span className={`text-right text-[13px] font-semibold tabular-nums ${incoming ? "text-emerald-600 dark:text-emerald-400" : ""}`}>
                  {incoming ? "+" : "-"}
                  {formatMoney(t.amount_poisha)}
                  <span className="block text-[10px] font-normal text-slate-400">Fee {formatMoney(t.fee_poisha)}</span>
                </span>
              </li>
            );
          })}
        </ul>
      )}
      {card.capped && (
        <p className="border-t border-black/5 px-4 py-2.5 text-xs leading-snug text-slate-500 dark:border-white/10 dark:text-slate-400">
          Showing the last {items.length}, the most I can show.
        </p>
      )}
    </div>
  );
}
