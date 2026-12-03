interface Props {
  on: boolean;
  label: string;
  busy: boolean;
  disabled: boolean;
  onToggle: () => void;
}

export function Toggle({ on, label, busy, disabled, onToggle }: Props) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={label}
      aria-busy={busy || undefined}
      disabled={disabled}
      onClick={onToggle}
      className={`relative inline-block h-7 w-12 shrink-0 rounded-full transition disabled:cursor-wait ${
        on ? "bg-bk-500 hover:bg-bk-600" : "bg-slate-300 hover:bg-slate-400 dark:bg-white/15"
      } ${busy ? "opacity-60" : ""}`}
    >
      <span className={`absolute top-1 h-5 w-5 rounded-full bg-white shadow transition-all ${on ? "left-6" : "left-1"}`} />
    </button>
  );
}
