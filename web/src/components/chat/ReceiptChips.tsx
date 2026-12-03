export const SWITCH_CHIP = "Switch customer to see it arrive";
const DONE_CHIP = "Done";

interface Props {
  /** The reply's own suggestions; shown after the two receipt chips, without repeats. */
  suggestions: string[];
  disabled: boolean;
  baseDelay: number;
  onChip: (text: string) => void;
  onDone: () => void;
}

/** Design screen 10: after a receipt, "Switch customer to see it arrive" (to the picker) and "Done". */
export function ReceiptChips({ suggestions, disabled, baseDelay, onChip, onDone }: Props) {
  const extra = suggestions.filter((s) => {
    const t = s.trim().toLowerCase();
    return t !== SWITCH_CHIP.toLowerCase() && t !== DONE_CHIP.toLowerCase();
  });
  const delay = (i: number) => ({ animationDelay: `${baseDelay + 0.2 + i * 0.1}s` });
  const outline =
    "chip rise shrink-0 rounded-full bg-white px-4 py-2 text-sm font-medium text-bk-600 shadow-sm ring-1 ring-bk-200 disabled:opacity-60 dark:bg-white/5 dark:text-bk-200 dark:ring-bk-500/40";
  return (
    <div className="relative shrink-0 px-3 pt-2">
      <p className="sr-only">Suggested replies</p>
      <div className="flex gap-2 overflow-x-auto pb-1">
        <button
          type="button"
          disabled={disabled}
          onClick={() => onChip(SWITCH_CHIP)}
          className="chip rise inline-flex shrink-0 items-center gap-1.5 rounded-full bg-gradient-to-r from-bk-500 to-fuchsia-600 px-4 py-2 text-sm font-semibold text-white shadow-lg shadow-bk-500/30 disabled:opacity-60"
          style={delay(0)}
        >
          <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M16 3l4 4-4 4M20 7H8M8 21l-4-4 4-4M4 17h12" />
          </svg>
          {SWITCH_CHIP}
        </button>
        <button type="button" disabled={disabled} onClick={onDone} className={outline} style={delay(1)}>
          {DONE_CHIP}
        </button>
        {extra.map((s, i) => (
          <button key={`${i}-${s}`} type="button" disabled={disabled} onClick={() => onChip(s)} className={outline} style={delay(i + 2)}>
            {s}
          </button>
        ))}
      </div>
    </div>
  );
}
