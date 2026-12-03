import type { ReactNode } from "react";
import type { Counterparty, ReceiptCard as ReceiptCardData } from "@/lib/api/types";
import { formatNumber, formatReceiptDateTime } from "@/lib/format";
import { formatMoney } from "@/lib/money";
import { actionLabel } from "./action-info";
import type { CardProps } from "./types";

const TITLES: Record<string, string> = {
  send_money: "Money sent",
  cash_out: "Cash out done",
  mobile_recharge: "Recharge done",
};

const PARTY_LABEL: Record<string, string> = { send_money: "To", cash_out: "Agent", mobile_recharge: "Number" };

function party(c: Counterparty): string {
  const num = formatNumber(c.number);
  if (c.name) return `${c.name} · ${num}`;
  return c.operator ? `${num} · ${c.operator}` : num;
}

function Check({ size }: { size: string }) {
  return (
    <svg viewBox="0 0 24 24" className={size} fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M5 12l5 5L20 7" />
    </svg>
  );
}

function Row({ label, strong, mono, children }: { label: string; strong?: boolean; mono?: boolean; children: ReactNode }) {
  return (
    <>
      <dt className={strong ? "font-semibold" : "text-slate-500 dark:text-slate-400"}>{label}</dt>
      <dd className={`text-right tabular-nums ${strong ? "font-semibold" : ""} ${mono ? "font-mono font-medium" : ""}`}>{children}</dd>
    </>
  );
}

/** Design screens 10 and 18 (auto-approved): the completed transaction. */
export function ReceiptCard({ card, text }: CardProps<ReceiptCardData>) {
  const title = TITLES[card.action] ?? "Done";
  const amount = formatMoney(card.amount_poisha);
  const fee = formatMoney(card.fee_poisha);

  const header = card.auto_approved ? (
    <div className="flex items-center gap-3 bg-gradient-to-r from-emerald-50 to-white px-4 py-3 dark:from-emerald-500/15 dark:to-transparent">
      <span className="pop grid h-10 w-10 shrink-0 place-items-center rounded-full bg-emerald-500 text-white shadow-lg shadow-emerald-500/40">
        <Check size="h-5 w-5" />
      </span>
      <span className="flex-1">
        <span className="block text-sm font-semibold text-emerald-700 dark:text-emerald-300">{title}</span>
        <span className="block text-xl font-bold tabular-nums">{amount}</span>
      </span>
      <span className="rounded-full bg-bk-50 px-2 py-0.5 text-[10.5px] font-semibold text-bk-600 ring-1 ring-bk-100 dark:bg-bk-500/15 dark:text-bk-200 dark:ring-bk-500/30">
        Auto-approved
      </span>
    </div>
  ) : (
    <div className="flex flex-col items-center bg-gradient-to-b from-emerald-50 to-white px-4 pb-3 pt-4 text-center dark:from-emerald-500/15 dark:to-transparent">
      <span className="relative grid h-12 w-12 place-items-center">
        <span className="halo absolute inset-0 rounded-full bg-emerald-400/40" />
        <span className="pop relative grid h-12 w-12 place-items-center rounded-full bg-emerald-500 text-white shadow-lg shadow-emerald-500/40">
          <Check size="h-6 w-6" />
        </span>
      </span>
      <p className="mt-2 text-sm font-semibold text-emerald-700 dark:text-emerald-300">{title}</p>
      <p className="text-2xl font-bold tabular-nums">{amount}</p>
    </div>
  );

  return (
    <div className="w-[84%] overflow-hidden rounded-2xl rounded-bl-md bg-white shadow-xl shadow-emerald-500/10 ring-1 ring-black/5 dark:bg-[#1F1824] dark:ring-white/10">
      {header}
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1.5 border-t border-dashed border-black/10 px-4 py-3 text-[12.5px] dark:border-white/15">
        <Row label="Transaction ID" mono>
          {card.transaction_code}
        </Row>
        <Row label="Action">{actionLabel(card.action)}</Row>
        <Row label={PARTY_LABEL[card.action] ?? "To"}>{party(card.counterparty)}</Row>
        {card.auto_approved ? (
          <Row label="Amount / Fee">
            {amount} / {fee}
          </Row>
        ) : (
          <>
            <Row label="Amount">{amount}</Row>
            <Row label="Fee">{fee}</Row>
          </>
        )}
        <Row label="New balance" strong>
          {formatMoney(card.balance_after_poisha)}
        </Row>
        <Row label="Date and time">{formatReceiptDateTime(card.created_at)}</Row>
      </dl>
      {text && <p className="whitespace-pre-line border-t border-black/5 px-4 py-3 text-[13px] leading-snug dark:border-white/10">{text}</p>}
    </div>
  );
}
