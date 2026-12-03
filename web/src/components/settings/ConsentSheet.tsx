import { ConfirmDialog } from "../ConfirmDialog";
import { ACTIONS, type ActionInfo } from "./actions";

interface Props {
  action: ActionInfo;
  busy: boolean;
  error: string | null;
  onNotNow: () => void;
  onAgree: () => void;
}

/** Design screen 17: explicit consent before auto-approve is turned on (R-10). */
export function ConsentSheet({ action, busy, error, onNotNow, onAgree }: Props) {
  const others = ACTIONS.filter((a) => a.key !== action.key).map((a) => a.label);
  const othersText = `${others[0]} and ${others[1]!.toLowerCase()}`;
  return (
    <ConfirmDialog
      title={`Turn on auto-approve for ${action.label}?`}
      icon={
        <svg viewBox="0 0 24 24" className="h-7 w-7" fill="currentColor" aria-hidden="true">
          <path d="M13 2L4 14h7l-1 8 9-12h-7z" />
        </svg>
      }
      body={
        <>
          <p className="mt-2 text-center text-[13px] leading-relaxed text-slate-600 dark:text-slate-300">
            Direct commands with every detail, like <b className="text-bk-600 dark:text-bk-200">&ldquo;{action.example}&rdquo;</b>, will run{" "}
            <b>without asking you to confirm</b>.
          </p>
          <ul className="mt-4 space-y-2 rounded-2xl bg-slate-50 p-3 text-[12.5px] dark:bg-white/5">
            <li className="flex gap-2">
              <span className="text-emerald-600 dark:text-emerald-400">&#10003;</span>Your PIN is still asked every time.
            </li>
            <li className="flex gap-2">
              <span className="text-emerald-600 dark:text-emerald-400">&#10003;</span>Requests and incomplete commands still ask to confirm.
            </li>
            <li className="flex gap-2">
              <span className="text-emerald-600 dark:text-emerald-400">&#10003;</span>Only {action.label}. {othersText} stay as they are.
            </li>
          </ul>
        </>
      }
      cancelLabel="Not now"
      confirmLabel="I agree, turn on"
      busy={busy}
      error={error}
      onCancel={onNotNow}
      onConfirm={onAgree}
    />
  );
}
