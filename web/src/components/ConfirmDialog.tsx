import type { ReactNode } from "react";

interface Props {
  title: string;
  body: ReactNode;
  icon?: ReactNode;
  cancelLabel: string;
  confirmLabel: string;
  busy?: boolean;
  error?: string | null;
  onCancel: () => void;
  onConfirm: () => void;
}

/** Centered modal sheet in the style of design screen 17. */
export function ConfirmDialog({ title, body, icon, cancelLabel, confirmLabel, busy, error, onCancel, onConfirm }: Props) {
  return (
    <div className="absolute inset-0 z-40">
      <div className="fade absolute inset-0 bg-[#1A0410]/55 backdrop-blur-[3px]" onClick={busy ? undefined : onCancel} />
      <div className="pointer-events-none absolute inset-0 flex items-center px-5">
        <section
          role="dialog"
          aria-modal="true"
          aria-labelledby="dlg-title"
          className="dialog pointer-events-auto w-full rounded-[28px] bg-white p-6 shadow-2xl dark:bg-[#18121C]"
          style={{ animationDelay: ".1s" }}
        >
          {icon && (
            <span className="zap mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-gradient-to-br from-bk-500 to-fuchsia-600 text-white shadow-lg shadow-bk-500/40">
              {icon}
            </span>
          )}
          <h2 id="dlg-title" className="rise-sm mt-4 text-center text-lg font-bold leading-snug" style={{ animationDelay: ".3s" }}>
            {title}
          </h2>
          <div className="rise-sm" style={{ animationDelay: ".38s" }}>
            {body}
          </div>
          {error && (
            <p role="alert" className="mt-3 rounded-xl bg-rose-50 px-3 py-2 text-center text-[13px] text-rose-700 dark:bg-rose-500/10 dark:text-rose-300">
              {error}
            </p>
          )}
          <div className="rise-sm mt-5 flex gap-3" style={{ animationDelay: ".54s" }}>
            <button
              type="button"
              onClick={onCancel}
              disabled={busy}
              className="flex-1 rounded-2xl bg-slate-100 py-3.5 text-center text-sm font-semibold text-slate-600 transition hover:bg-slate-200 disabled:opacity-60 dark:bg-white/5 dark:text-slate-300"
            >
              {cancelLabel}
            </button>
            <button
              type="button"
              onClick={onConfirm}
              disabled={busy}
              className="flex-[1.4] rounded-2xl bg-gradient-to-r from-bk-500 to-fuchsia-600 py-3.5 text-center text-sm font-semibold text-white shadow-lg shadow-bk-500/30 transition hover:shadow-xl active:scale-[.98] disabled:opacity-70"
            >
              {busy ? "Please wait..." : confirmLabel}
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}
