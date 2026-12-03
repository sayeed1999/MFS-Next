import type { BalanceCard as BalanceCardData } from "@/lib/api/types";
import { formatDateTime } from "@/lib/format";
import { formatMoney } from "@/lib/money";
import type { CardProps } from "./types";

/** Design screen 03. */
export function BalanceCard({ card, text }: CardProps<BalanceCardData>) {
  return (
    <div className="w-[80%] overflow-hidden rounded-2xl rounded-bl-md bg-white shadow-lg shadow-bk-500/10 ring-1 ring-black/5 dark:bg-[#1F1824] dark:ring-white/10">
      <div className="relative overflow-hidden bg-gradient-to-br from-bk-500 to-fuchsia-700 px-4 py-4 text-white">
        <div className="pointer-events-none absolute -right-6 -top-8 h-24 w-24 rounded-full bg-white/15 blur-xl" />
        <p className="text-[11px] font-semibold uppercase tracking-wider text-white/75">Available balance</p>
        <p className="pop mt-1 text-3xl font-bold tabular-nums" style={{ animationDelay: ".3s" }}>
          {formatMoney(card.balance_poisha)}
        </p>
        <p className="mt-1 text-xs text-white/75">Checked at {formatDateTime(card.checked_at)}</p>
      </div>
      {text && <p className="whitespace-pre-line px-4 py-3 text-[14px] leading-snug">{text}</p>}
    </div>
  );
}
