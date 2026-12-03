"use client";

import { useEffect, useState } from "react";
import type { ProcessingCard as ProcessingCardData } from "@/lib/api/types";
import { STEP_MS } from "./processing";
import type { CardProps } from "./types";

function Spinner() {
  return <span className="block h-5 w-5 animate-spin rounded-full border-2 border-bk-100 border-t-bk-500" />;
}

function Result({ failed }: { failed: boolean }) {
  return (
    <span className={`pop grid h-5 w-5 place-items-center rounded-full text-white ${failed ? "bg-red-500" : "bg-emerald-500"}`}>
      <svg viewBox="0 0 24 24" className="h-3 w-3" fill="none" stroke="currentColor" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d={failed ? "M6 6l12 12M18 6L6 18" : "M5 12l5 5L20 7"} />
      </svg>
    </span>
  );
}

/** Design screen 10: the steps appear one by one, each spinning then resolving; a failed step is red. */
export function ProcessingCard({ card, text }: CardProps<ProcessingCardData>) {
  // tick = how many steps have resolved; step `tick` is the one spinning.
  const [tick, setTick] = useState(0);
  const total = card.steps.length;

  useEffect(() => {
    if (tick >= total) return;
    const t = setTimeout(() => setTick((n) => n + 1), STEP_MS);
    return () => clearTimeout(t);
  }, [tick, total]);

  return (
    <div className="w-[70%] rounded-2xl rounded-bl-md bg-white px-4 py-3 shadow-sm ring-1 ring-black/5 dark:bg-[#1F1824] dark:ring-white/10">
      <ol className="space-y-2.5 text-[13px]" aria-label="Processing steps" aria-live="polite">
        {card.steps.map((s, i) => {
          if (i > tick) return null;
          const resolved = i < tick;
          const failed = s.status === "failed";
          const last = i === total - 1;
          return (
            <li
              key={`${i}-${s.label}`}
              className={`rise-sm flex items-center gap-2.5 ${resolved && failed ? "font-semibold text-red-600 dark:text-red-400" : last ? "font-semibold" : ""}`}
            >
              <span className="relative h-5 w-5 shrink-0" aria-hidden="true">
                {resolved ? <Result failed={failed} /> : <Spinner />}
              </span>
              {s.label}
              {resolved && <span className="sr-only">{failed ? " failed" : " done"}</span>}
            </li>
          );
        })}
      </ol>
      {text && tick >= total && <p className="fade mt-2.5 whitespace-pre-line text-[13px] leading-snug">{text}</p>}
    </div>
  );
}
