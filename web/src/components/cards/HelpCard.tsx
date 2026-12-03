import type { ReactNode } from "react";
import type { HelpCard as HelpCardData } from "@/lib/api/types";
import type { CardProps } from "./types";

const svg = (children: ReactNode) => (
  <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
);

// Look per action from design screen 19 (action keys from contracts/ai.md).
const LOOK: Record<string, { tile: string; icon: ReactNode }> = {
  view_balance: { tile: "from-bk-500 to-fuchsia-600", icon: svg(<><rect x="3" y="6" width="18" height="13" rx="3" /><path d="M3 10h18" /></>) },
  send_money: { tile: "from-fuchsia-500 to-violet-600", icon: svg(<><path d="M22 2L11 13" /><path d="M22 2l-7 20-4-9-9-4z" /></>) },
  cash_out: { tile: "from-rose-500 to-bk-600", icon: svg(<path d="M3 9l1.5-5h15L21 9M4 9v11h16V9M3 9h18" />) },
  mobile_recharge: { tile: "from-violet-500 to-indigo-600", icon: svg(<><rect x="6" y="2" width="12" height="20" rx="3" /><path d="M11 18h2" /></>) },
};
const FALLBACK = { tile: "from-slate-500 to-slate-700", icon: svg(<><circle cx="12" cy="12" r="9" /><path d="M12 8v4M12 16h.01" /></>) };

/** Design screen 19: the 4 actions, one example each; tapping an example sends it. */
export function HelpCard({ card, text, onSend, busy }: CardProps<HelpCardData>) {
  return (
    <div className="w-[84%] overflow-hidden rounded-2xl rounded-bl-md bg-white shadow-lg shadow-bk-500/10 ring-1 ring-black/5 dark:bg-[#1F1824] dark:ring-white/10">
      {text && <p className="whitespace-pre-line px-4 pb-2 pt-3 text-[14px] leading-snug">{text}</p>}
      <ul className="space-y-1.5 px-2 pb-2">
        {card.actions.map((a, i) => {
          const look = LOOK[a.action] ?? FALLBACK;
          return (
            <li key={a.action} className="rise" style={{ animationDelay: `${0.25 + i * 0.1}s` }}>
              <button
                type="button"
                disabled={busy}
                onClick={() => onSend(a.example)}
                className="flex w-full items-center gap-3 rounded-xl px-2 py-2 text-left transition hover:bg-bk-50 disabled:opacity-60 dark:hover:bg-white/5"
              >
                <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br text-white ${look.tile}`}>{look.icon}</span>
                <span className="min-w-0">
                  <span className="block text-[13px] font-semibold">{a.label}</span>
                  <span className="block truncate text-xs text-bk-600 dark:text-bk-200">&ldquo;{a.example}&rdquo;</span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>
      <p className="border-t border-black/5 px-4 py-2.5 text-xs leading-snug text-slate-500 dark:border-white/10 dark:text-slate-400">
        Things like paying bills, adding money, or merchant payments aren&apos;t available yet. You can say &ldquo;cancel&rdquo; at any time.
      </p>
    </div>
  );
}
