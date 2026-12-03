"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import type { Customer } from "@/lib/api/types";
import { formatNumber, initials } from "@/lib/format";
import { formatMoney } from "@/lib/money";
import { AppLogo } from "./AppLogo";

interface Props {
  customer: Customer | null;
  /** Latest balance from a chat reply; falls back to the customer's balance. */
  balancePoisha?: number | null;
  error?: string | null;
}

/** Counts from the last shown value to `target` (e.g. after a receipt), instead of jumping. */
function useTween(target: number | null, ms = 900): number | null {
  const [shown, setShown] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    if (target === null) return;
    const start = from.current ?? target;
    const t0 = performance.now();
    let raf = requestAnimationFrame(function step(now) {
      const p = start === target ? 1 : Math.min(1, (now - t0) / ms);
      const v = Math.round(start + (target - start) * (1 - (1 - p) ** 3));
      from.current = v;
      setShown(v);
      if (p < 1) raf = requestAnimationFrame(step);
    });
    return () => cancelAnimationFrame(raf);
  }, [target, ms]);
  return target === null ? null : shown;
}

/** Chat header: who I am (tap to switch), balance, settings. */
export function Header({ customer, balancePoisha, error }: Props) {
  const balance = useTween(balancePoisha ?? customer?.balance_poisha ?? null);
  return (
    <header className="relative shrink-0 overflow-hidden bg-gradient-to-br from-bk-500 via-bk-600 to-[#6E0839] px-4 pb-4 pt-5 text-white">
      <div className="pointer-events-none absolute -right-10 -top-16 h-40 w-40 rounded-full bg-white/10 blur-2xl" />
      <div className="relative mb-3 flex items-center gap-2">
        <AppLogo />
        <span className="text-[13px] font-bold tracking-tight">MFS Next</span>
        <span className="ml-auto rounded-full bg-white/15 px-2 py-0.5 text-[10px] font-medium text-white/85">
          Demo &middot; no real money
        </span>
      </div>
      <div className="relative flex items-center gap-3">
        <Link href="/" className="flex min-w-0 flex-1 items-center gap-3 rounded-2xl transition hover:bg-white/10">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-white/20 text-sm font-bold ring-2 ring-white/40">
            {customer ? initials(customer.name) : ""}
          </span>
          <span className="min-w-0">
            {customer ? (
              <>
                <span className="block truncate text-[15px] font-semibold leading-tight">{customer.name}</span>
                <span className="block text-xs text-white/75">
                  {formatNumber(customer.number)}
                  <span className="ml-1 rounded-full bg-white/20 px-1.5 py-px text-[10px] font-medium">Switch</span>
                </span>
              </>
            ) : error ? (
              <span className="block text-xs text-white/85">{error}</span>
            ) : (
              <span className="block h-4 w-28 animate-pulse rounded bg-white/25" aria-label="Loading account" />
            )}
          </span>
        </Link>
        <div className="text-right">
          <span className="block text-[10px] uppercase tracking-widest text-white/70">Balance</span>
          <span className="block text-base font-bold tabular-nums">{balance === null ? "..." : formatMoney(balance)}</span>
        </div>
        <Link href="/settings" aria-label="Settings" className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-white/15 transition hover:bg-white/25">
          <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
            <path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1" />
            <circle cx="15" cy="6" r="2" />
            <circle cx="9" cy="12" r="2" />
            <circle cx="17" cy="18" r="2" />
          </svg>
        </Link>
      </div>
    </header>
  );
}
