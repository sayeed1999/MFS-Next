import type { ReactNode } from "react";

interface Props {
  suggestions: string[];
  disabled: boolean;
  onSend: (text: string) => void;
  /** Seconds before the first chip rises, e.g. to wait for processing steps. */
  baseDelay?: number;
  /** Optional custom element for a chip (e.g. an agent row); return null for the default pill. */
  renderChip?: (text: string, index: number) => ReactNode | null;
}

type Kind = "confirm" | "cancel" | "amount" | "plain";

const AMOUNT = /^৳?\s?\d[\d,]*(\.\d+)?\s?(tk|taka)?$/i;

function kindOf(s: string): Kind {
  const t = s.trim().toLowerCase();
  if (t === "confirm" || t === "yes") return "confirm";
  if (t === "cancel" || t === "no" || t === "stop") return "cancel";
  if (AMOUNT.test(t)) return "amount";
  return "plain";
}

const PRIMARY = "bg-gradient-to-r from-bk-500 to-fuchsia-600 text-white shadow-lg shadow-bk-500/30";
const OUTLINE = "bg-white text-bk-600 shadow-sm ring-1 ring-bk-200 dark:bg-white/5 dark:text-bk-200 dark:ring-bk-500/40";
const MUTED = "bg-white text-slate-600 shadow-sm ring-1 ring-slate-200 dark:bg-white/5 dark:text-slate-300 dark:ring-white/10";

/** Reply chips from the last reply; tapping one sends its text. Styled as in design screens 05 to 07. */
export function SuggestionChips({ suggestions, disabled, onSend, baseDelay = 0, renderChip }: Props) {
  if (suggestions.length === 0) return null;
  const firstAmount = suggestions.findIndex((s) => kindOf(s) === "amount");
  const custom = renderChip ? suggestions.map((s, i) => renderChip(s, i)) : [];
  const stacked = custom.some(Boolean);

  return (
    <div className="relative shrink-0 px-3 pt-2">
      <p className="sr-only">Suggested replies</p>
      <div className={stacked ? "flex flex-col gap-2 pb-1" : "flex gap-2 overflow-x-auto pb-1"}>
        {suggestions.map((s, i) => {
          const delay = { animationDelay: `${baseDelay + 0.2 + i * 0.1}s` };
          if (custom[i]) return <div key={`${i}-${s}`} className="contents">{custom[i]}</div>;
          const kind = kindOf(s);
          const amountLabel = kind === "amount" && /^\d/.test(s.trim()) ? `৳${s.trim()}` : s;
          const look =
            kind === "confirm" || (kind === "amount" && i === firstAmount)
              ? PRIMARY
              : kind === "cancel"
                ? MUTED
                : OUTLINE;
          const shape = kind === "amount" || kind === "confirm" ? "px-5 font-semibold tabular-nums" : "px-4 font-medium";
          return (
            <button
              key={`${i}-${s}`}
              type="button"
              disabled={disabled}
              onClick={() => onSend(s)}
              aria-label={kind === "amount" ? s : undefined}
              className={`chip ${kind === "confirm" ? "glow" : "rise"} inline-flex shrink-0 items-center gap-1.5 rounded-full py-2 text-sm disabled:opacity-60 ${shape} ${look} ${stacked ? "self-start" : ""}`}
              style={delay}
            >
              {kind === "confirm" && (
                <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M5 12l5 5L20 7" />
                </svg>
              )}
              {kind === "amount" ? amountLabel : s}
            </button>
          );
        })}
      </div>
    </div>
  );
}
