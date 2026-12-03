"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { triesText } from "../cards/PinRequestCard";

const PIN_LENGTH = 5;
const KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "", "0", "del"] as const;

interface Props {
  /** From the latest `pin_request` card; below 3 means the last PIN was wrong (design 09). */
  triesLeft: number;
  /** A request error to show in the sheet (e.g. the bank is unreachable). */
  error: string | null;
  busy: boolean;
  onAuthorise: (pin: string) => void;
  onCancel: () => void;
}

/**
 * Design screens 08 and 09. The PIN lives only in this component's state and the POST /pin body:
 * it is never shown, never logged, and never sent as a chat message. Remount (new `key`) after a wrong PIN.
 */
export function PinSheet({ triesLeft, error, busy, onAuthorise, onCancel }: Props) {
  const [pin, setPin] = useState("");
  const sheet = useRef<HTMLElement>(null);
  const wrong = triesLeft < 3;
  const full = pin.length === PIN_LENGTH;

  const press = useCallback(
    (k: string) => {
      if (busy) return;
      if (k === "del") setPin((p) => p.slice(0, -1));
      else if (/^\d$/.test(k)) setPin((p) => (p.length < PIN_LENGTH ? p + k : p));
    },
    [busy],
  );

  const authorise = useCallback(() => {
    if (!full || busy) return;
    onAuthorise(pin);
  }, [full, busy, onAuthorise, pin]);

  useEffect(() => {
    sheet.current?.focus();
  }, []);

  // Typing on a keyboard works too.
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (/^\d$/.test(e.key)) press(e.key);
      else if (e.key === "Backspace") press("del");
      else if (e.key === "Enter") authorise();
      else return;
      e.preventDefault();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [press, authorise]);

  return (
    <div className="absolute inset-0 z-20">
      <div className="fade absolute inset-0 bg-[#1A0410]/55 backdrop-blur-[3px]" aria-hidden="true" />
      <section
        ref={sheet}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-labelledby="pin-title"
        className="sheet absolute inset-x-0 bottom-0 rounded-t-[32px] bg-white px-6 pb-7 pt-3 shadow-[0_-20px_60px_rgba(0,0,0,.25)] outline-none dark:bg-[#18121C]"
      >
        <div className="mx-auto mb-5 h-1.5 w-10 rounded-full bg-slate-200 dark:bg-white/15" />
        <div className="flex flex-col items-center text-center">
          <span
            className={`grid h-14 w-14 place-items-center rounded-2xl text-white ${
              wrong ? "bg-red-500 shadow-lg shadow-red-500/30" : "lockpulse bg-gradient-to-br from-bk-500 to-fuchsia-600"
            }`}
          >
            <svg viewBox="0 0 24 24" className="h-7 w-7" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <rect x="4" y="10" width="16" height="11" rx="3" />
              <path d="M8 10V7a4 4 0 0 1 8 0v3" />
              {wrong ? <path d="M12 14v3" /> : <circle cx="12" cy="15.5" r="1.3" fill="currentColor" />}
            </svg>
          </span>
          <h2 id="pin-title" className="mt-3 text-lg font-bold">
            Enter your PIN
          </h2>
          {!wrong && (
            <p className="mt-1 text-[13px] text-slate-500 dark:text-slate-400">
              To authorise this transaction. Your PIN stays hidden and is never shown in the chat.
            </p>
          )}
        </div>

        <div className={wrong ? "shake mt-4" : "mt-5"}>
          <p aria-hidden="true" className="mb-1.5 block text-center text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            5-digit PIN
          </p>
          <div
            role="img"
            aria-describedby={wrong ? "pin-error" : undefined}
            aria-label={`5-digit PIN: ${pin.length} of ${PIN_LENGTH} digits entered`}
            className={`mx-auto flex w-56 justify-center gap-3 rounded-2xl py-4 ring-2 ${
              wrong && pin.length === 0
                ? "bg-red-50 ring-red-500 dark:bg-red-500/10"
                : "bg-slate-50 ring-bk-500/60 dark:bg-white/5"
            }`}
          >
            {Array.from({ length: PIN_LENGTH }, (_, i) => (
              <span
                key={i}
                className={`h-3.5 w-3.5 rounded-full transition ${
                  i < pin.length ? "scale-110 bg-bk-500 dark:bg-bk-200" : "bg-slate-300 dark:bg-white/20"
                }`}
              />
            ))}
          </div>
          {!wrong && <p className="mt-2 text-center text-[11px] text-slate-400">Demo PIN: 12345 &middot; 3 tries allowed</p>}
        </div>

        {wrong && (
          <div
            id="pin-error"
            role="alert"
            className="rise-sm mx-auto mt-3 flex max-w-[300px] items-start gap-2 rounded-2xl bg-red-50 px-3 py-2.5 text-[13px] text-red-700 ring-1 ring-red-200 dark:bg-red-500/10 dark:text-red-300 dark:ring-red-500/30"
          >
            <svg viewBox="0 0 24 24" className="mt-px h-4 w-4 shrink-0" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true">
              <circle cx="12" cy="12" r="9" />
              <path d="M12 8v5M12 16h.01" />
            </svg>
            <span>
              <b>That PIN is wrong.</b> You have {triesText(triesLeft)}. After 3 wrong tries the transaction is cancelled and nothing moves.
            </span>
          </div>
        )}
        {error && (
          <p role="alert" className="mx-auto mt-3 max-w-[300px] text-center text-[13px] text-red-700 dark:text-red-300">
            {error}
          </p>
        )}

        <div className="mt-4 grid grid-cols-3 gap-2 text-center text-xl font-semibold">
          {KEYS.map((k, i) =>
            k === "" ? (
              <span key={i} />
            ) : (
              <button
                key={k}
                type="button"
                disabled={busy}
                onClick={() => press(k)}
                aria-label={k === "del" ? "Delete last digit" : k}
                className="key grid place-items-center rounded-2xl py-2.5 hover:bg-slate-100 disabled:opacity-60 dark:hover:bg-white/5"
              >
                {k === "del" ? (
                  <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M21 5H9l-7 7 7 7h12a1 1 0 0 0 1-1V6a1 1 0 0 0-1-1z" />
                    <path d="M17 9l-6 6M11 9l6 6" />
                  </svg>
                ) : (
                  k
                )}
              </button>
            ),
          )}
        </div>

        <div className="mt-4 flex gap-3">
          <button
            type="button"
            disabled={busy}
            onClick={onCancel}
            className="flex-1 rounded-2xl bg-slate-100 py-3.5 text-center text-sm font-semibold text-slate-600 transition hover:bg-slate-200 disabled:opacity-60 dark:bg-white/5 dark:text-slate-300"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={!full || busy}
            onClick={authorise}
            className="flex-[2] rounded-2xl bg-gradient-to-r from-bk-500 to-fuchsia-600 py-3.5 text-center text-sm font-semibold text-white shadow-lg shadow-bk-500/30 transition hover:shadow-xl active:scale-[.98] disabled:opacity-50"
          >
            {busy ? "Checking..." : "Authorise"}
          </button>
        </div>
      </section>
    </div>
  );
}
