"use client";

import { type FormEvent, useState } from "react";
import { CHAT_MODE, type ComposerMode, WELCOME_MODE } from "./composer-mode";

export const MAX_MESSAGE = 500;

interface Props {
  variant: "welcome" | "chat";
  busy: boolean;
  disabled: boolean;
  onSend: (text: string) => void;
  /** Label, placeholder and hint for the current step; defaults by variant. */
  mode?: ComposerMode;
}

/** Message box. Enter sends; 1 to 500 characters after trimming (contracts/api.md). */
export function Composer({ variant, busy, disabled, onSend, mode }: Props) {
  const [value, setValue] = useState("");
  const trimmed = value.trim();
  const canSend = !busy && !disabled && trimmed.length >= 1 && trimmed.length <= MAX_MESSAGE;
  const welcome = variant === "welcome";
  const m = mode ?? (welcome ? WELCOME_MODE : CHAT_MODE);

  function submit(e: FormEvent) {
    e.preventDefault();
    if (!canSend) return;
    onSend(trimmed);
    setValue("");
  }

  return (
    <form
      onSubmit={submit}
      className={
        welcome
          ? "shrink-0 border-t border-black/5 bg-white/80 px-3 pb-5 pt-2 backdrop-blur dark:border-white/10 dark:bg-[#140F18]/80"
          : "shrink-0 px-3 pb-5 pt-2"
      }
    >
      <label htmlFor="msg" className="flex justify-between px-3 pb-1 text-[11px] font-medium text-slate-500 dark:text-slate-400">
        {m.label}
        {value.length > MAX_MESSAGE - 50 && (
          <span className={value.length > MAX_MESSAGE ? "text-rose-600" : undefined}>
            {value.length}/{MAX_MESSAGE}
          </span>
        )}
      </label>
      <div
        className={`flex items-center gap-2 rounded-full py-1.5 pl-4 pr-1.5 ring-1 ring-slate-200 transition focus-within:ring-2 focus-within:ring-bk-500 dark:bg-white/5 dark:ring-white/10 ${
          welcome ? "bg-slate-100" : "bg-white shadow-sm"
        }`}
      >
        {m.prefix && (
          <span className="text-sm font-semibold text-bk-500" aria-hidden="true">
            {m.prefix}
          </span>
        )}
        <input
          id="msg"
          type="text"
          inputMode={m.numeric ? "numeric" : undefined}
          autoComplete="off"
          maxLength={MAX_MESSAGE}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          disabled={disabled}
          className="min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-slate-400"
          placeholder={m.placeholder}
        />
        <button
          type="submit"
          disabled={!canSend}
          aria-label="Send"
          className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-gradient-to-br from-bk-500 to-fuchsia-600 text-white shadow-md shadow-bk-500/30 transition active:scale-95 disabled:opacity-50"
        >
          <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M12 19V5M5 12l7-7 7 7" />
          </svg>
        </button>
      </div>
      {m.hint && <p className="px-3 pt-1 text-[11px] text-slate-400">{m.hint}</p>}
    </form>
  );
}
