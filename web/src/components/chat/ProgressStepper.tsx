import { Fragment } from "react";
import type { Progress } from "@/lib/api/types";
import { actionInfo, actionLabel } from "../cards/action-info";

/** "Send money · Receiver ✓ › Amount › Confirm" (design screens 05 to 07): done steps green, the current one pink. */
export function ProgressStepper({ progress, delay = 0 }: { progress: Progress; delay?: number }) {
  const current = progress.steps.findIndex((s) => !s.done);
  const label = actionLabel(progress.action);
  const spoken = progress.steps
    .map((s, i) => `${s.label} ${s.done ? "done" : i === current ? "current" : "to do"}`)
    .join(", ");
  return (
    <div className="mb-2 ml-9">
      <div
        className="pop inline-flex flex-wrap items-center gap-1.5 rounded-full bg-bk-50 px-2.5 py-1 text-[11px] font-semibold text-bk-600 ring-1 ring-bk-100 dark:bg-bk-500/15 dark:text-bk-200 dark:ring-bk-500/30"
        style={delay ? { animationDelay: `${delay}s` } : undefined}
        role="status"
        aria-label={`${label} progress: ${spoken}`}
      >
        <span className="[&>svg]:h-3 [&>svg]:w-3" aria-hidden="true">
          {actionInfo(progress.action)?.icon}
        </span>
        <span aria-hidden="true">{label} &middot;</span>
        {progress.steps.map((s, i) => {
          const color = s.done
            ? "text-emerald-600 dark:text-emerald-400"
            : i === current
              ? "text-bk-500"
              : "text-slate-400";
          return (
            <Fragment key={s.key}>
              {i > 0 && (
                <span aria-hidden="true" className={s.done ? "text-emerald-600 dark:text-emerald-400" : i === current ? undefined : "text-slate-400"}>
                  &rsaquo;
                </span>
              )}
              <span aria-hidden="true" className={color}>
                {s.label}
                {s.done && " ✓"}
              </span>
            </Fragment>
          );
        })}
      </div>
    </div>
  );
}
