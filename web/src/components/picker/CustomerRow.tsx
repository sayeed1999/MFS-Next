import type { DemoCustomer } from "@/lib/api/types";
import { formatNumber, initials } from "@/lib/format";
import { formatMoney } from "@/lib/money";

// Avatar colours from design screen 01, assigned by list position.
const AVATARS = [
  "bg-gradient-to-br from-bk-500 to-fuchsia-600", "bg-sky-500", "bg-amber-500", "bg-emerald-500", "bg-violet-500",
  "bg-rose-500", "bg-teal-500", "bg-indigo-500", "bg-orange-500", "bg-cyan-600",
  "bg-pink-400", "bg-lime-600", "bg-fuchsia-500", "bg-blue-600", "bg-purple-600",
  "bg-slate-600", "bg-red-500", "bg-yellow-600", "bg-emerald-700", "bg-stone-500",
];

interface Props {
  customer: DemoCustomer;
  index: number;
  current: boolean;
  busy: boolean;
  disabled: boolean;
  onPick: () => void;
}

export function CustomerRow({ customer, index, current, busy, disabled, onPick }: Props) {
  return (
    <li className={index < 8 ? "rise" : undefined} style={index < 8 ? { animationDelay: `${0.25 + index * 0.05}s` } : undefined}>
      <button
        type="button"
        onClick={onPick}
        disabled={disabled}
        aria-current={current ? "true" : undefined}
        className={`flex w-full items-center gap-3 rounded-2xl bg-white px-3 py-2.5 text-left shadow-sm ring-1 transition hover:-translate-y-0.5 hover:shadow-md disabled:cursor-wait disabled:hover:translate-y-0 dark:bg-[#1A1320] ${
          current ? "ring-bk-500/40 dark:ring-bk-500/50" : "ring-black/5 dark:ring-white/10"
        }`}
      >
        <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-full text-sm font-bold text-white ${AVATARS[index % AVATARS.length]}`}>
          {initials(customer.name)}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[15px] font-semibold">{customer.name}</span>
          <span className="block text-xs text-slate-500 dark:text-slate-400">
            {formatNumber(customer.number)} &middot; PIN {customer.demo_pin}
          </span>
        </span>
        {busy ? (
          <span className="h-5 w-5 animate-spin rounded-full border-2 border-bk-200 border-t-bk-500" aria-label="Starting chat" />
        ) : (
          <span className="text-right text-sm font-semibold tabular-nums">{formatMoney(customer.balance_poisha)}</span>
        )}
      </button>
    </li>
  );
}
