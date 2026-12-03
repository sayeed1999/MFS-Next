import type { ReactNode } from "react";
import type { Counterparty, SummaryCard as SummaryCardData } from "@/lib/api/types";
import { formatNumber } from "@/lib/format";
import { formatMoney } from "@/lib/money";
import { actionLabel } from "./action-info";
import type { CardProps } from "./types";

const icon = (children: ReactNode, size = "h-5 w-5") => (
  <svg viewBox="0 0 24 24" className={size} fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
);

interface Variant {
  tile: string;
  tileIcon: ReactNode;
  band: string;
  labelColor: string;
  /** Big number in the header: what the customer pays (cash out shows the total). */
  headline: (c: SummaryCardData) => number;
  feeLabel: string;
}

const SEND: Variant = {
  tile: "rounded-full bg-sky-500 ring-4 ring-white dark:ring-[#1F1824]",
  tileIcon: icon(<><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" /></>),
  band: "from-bk-50 dark:from-bk-500/15",
  labelColor: "text-bk-600 dark:text-bk-200",
  headline: (c) => c.amount_poisha,
  feeLabel: "Fee",
};

// Design screens 07 (send money), 13 (cash out), 15 (mobile recharge).
const VARIANTS: Record<string, Variant> = {
  send_money: SEND,
  cash_out: {
    tile: "rounded-xl bg-gradient-to-br from-bk-500 to-fuchsia-600",
    tileIcon: icon(<path d="M3 9l1.5-5h15L21 9M4 9v11h16V9M3 9h18M9 20v-6h6v6" />),
    band: "from-bk-50 dark:from-bk-500/15",
    labelColor: "text-bk-600 dark:text-bk-200",
    headline: (c) => c.total_poisha,
    feeLabel: "Fee (1.85%)",
  },
  mobile_recharge: {
    tile: "rounded-xl bg-gradient-to-br from-violet-500 to-indigo-600",
    tileIcon: icon(<><rect x="6" y="2" width="12" height="20" rx="3" /><path d="M11 18h2M12.5 7L10 11h4l-2.5 4" /></>),
    band: "from-violet-50 dark:from-violet-500/15",
    labelColor: "text-violet-600 dark:text-violet-300",
    headline: (c) => c.amount_poisha,
    feeLabel: "Fee",
  },
};

function Row({ label, strong, children }: { label: string; strong?: boolean; children: ReactNode }) {
  return (
    <>
      <dt className={strong ? "font-semibold" : "text-slate-500 dark:text-slate-400"}>{label}</dt>
      <dd className={`text-right tabular-nums ${strong ? "font-semibold" : ""}`}>{children}</dd>
    </>
  );
}

/** Counterparty rows: "To" (send), "Agent" (cash out), or "Number" + "Operator" (recharge). */
function PartyRows({ action, party, own }: { action: string; party: Counterparty; own: boolean }) {
  if (action === "mobile_recharge") {
    return (
      <>
        <Row label="Number">
          <span className="font-medium">{formatNumber(party.number)}</span>
          {own && <span className="block text-xs font-normal text-slate-500 dark:text-slate-400">Your own number</span>}
        </Row>
        <Row label="Operator">{party.operator ?? "Unknown"}</Row>
      </>
    );
  }
  return (
    <Row label={action === "cash_out" ? "Agent" : "To"}>
      {party.name ? (
        <>
          <span className="font-medium">{party.name}</span>
          <span className="block text-xs font-normal text-slate-500 dark:text-slate-400">{formatNumber(party.number)}</span>
        </>
      ) : (
        <span className="font-medium">{formatNumber(party.number)}</span>
      )}
    </Row>
  );
}

function who(party: Counterparty): string {
  const num = formatNumber(party.number);
  if (party.name) return `${party.name} (${num})`;
  return party.operator ? `${num} (${party.operator})` : num;
}

/** One sentence for the confirm-skipped bubble (design 18). */
function sentence(c: SummaryCardData): string {
  const fee = c.fee_poisha === 0 ? "no fee" : `fee ${formatMoney(c.fee_poisha)}, total ${formatMoney(c.total_poisha)}`;
  const amount = formatMoney(c.amount_poisha);
  if (c.action === "cash_out") return `Cashing out ${amount} at ${who(c.counterparty)}, ${fee}.`;
  if (c.action === "mobile_recharge") return `Recharging ${amount} to ${who(c.counterparty)}, ${fee}.`;
  return `Sending ${amount} to ${who(c.counterparty)}, ${fee}.`;
}

/** Confirmation summary (R-05), generic over `action`. With `confirm_skipped` it is the auto-approve bubble (R-10). */
export function SummaryCard({ card, text, customerNumber }: CardProps<SummaryCardData>) {
  if (card.confirm_skipped) {
    return (
      <div className="max-w-[80%] rounded-2xl rounded-bl-md bg-white px-3.5 py-3 text-[14px] leading-snug shadow-sm ring-1 ring-black/5 dark:bg-[#1F1824] dark:ring-white/10">
        <span className="mb-1.5 inline-flex items-center gap-1 rounded-full bg-gradient-to-r from-bk-500 to-fuchsia-600 px-2 py-0.5 text-[10.5px] font-semibold text-white">
          <svg viewBox="0 0 24 24" className="h-3 w-3" fill="currentColor" aria-hidden="true">
            <path d="M13 2L4 14h7l-1 8 9-12h-7z" />
          </svg>
          Confirm skipped
        </span>
        <span className="block font-medium">{sentence(card)}</span>
        <span className="mt-0.5 block text-xs text-slate-500 dark:text-slate-400">
          Balance after: <span className="tabular-nums">{formatMoney(card.balance_after_poisha)}</span>
        </span>
        {text && <span className="mt-1.5 block whitespace-pre-line">{text}</span>}
      </div>
    );
  }

  const v = VARIANTS[card.action] ?? SEND;
  const own = customerNumber !== null && card.counterparty.number === customerNumber;
  return (
    <div className="w-[82%] overflow-hidden rounded-2xl rounded-bl-md bg-white shadow-lg shadow-bk-500/10 ring-1 ring-black/5 dark:bg-[#1F1824] dark:ring-white/10">
      <div className={`flex items-center gap-3 border-b border-black/5 bg-gradient-to-r to-white px-4 py-3 dark:border-white/10 dark:to-transparent ${v.band}`}>
        <span className={`grid h-10 w-10 shrink-0 place-items-center text-white ${v.tile}`}>{v.tileIcon}</span>
        <span className="flex-1">
          <span className={`block text-[11px] font-semibold uppercase tracking-wider ${v.labelColor}`}>{actionLabel(card.action)}</span>
          <span className="block text-2xl font-bold tabular-nums">{formatMoney(v.headline(card))}</span>
        </span>
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1.5 px-4 py-3 text-[13px]">
        <PartyRows action={card.action} party={card.counterparty} own={own} />
        <Row label="Amount">{formatMoney(card.amount_poisha)}</Row>
        <Row label={v.feeLabel}>{formatMoney(card.fee_poisha)}</Row>
        <Row label="Total" strong>
          {formatMoney(card.total_poisha)}
        </Row>
        <Row label="Balance after">{formatMoney(card.balance_after_poisha)}</Row>
      </dl>
      {text && <p className="whitespace-pre-line border-t border-black/5 px-4 py-3 text-[14px] font-semibold dark:border-white/10">{text}</p>}
    </div>
  );
}
