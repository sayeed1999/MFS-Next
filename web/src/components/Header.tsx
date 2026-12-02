"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { getCustomer } from "@/lib/api/client";
import type { Customer } from "@/lib/api/types";
import { formatMoney } from "@/lib/money";
import { getCustomerId } from "@/lib/session";
import { AppLogo } from "./AppLogo";

function initials(name: string): string {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]!.toUpperCase()).join("");
}

export function Header() {
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const id = getCustomerId();
    if (!id) return;
    getCustomer(id).then(setCustomer).catch(() => setFailed(true));
  }, []);

  return (
    <header className="relative overflow-hidden bg-gradient-to-br from-bk-500 via-bk-600 to-[#6E0839] px-4 pb-4 pt-5 text-white">
      <div className="pointer-events-none absolute -right-10 -top-16 h-40 w-40 rounded-full bg-white/10 blur-2xl" />
      <div className="relative flex items-center gap-2">
        <AppLogo />
        <span className="text-[13px] font-bold tracking-tight">MFS Next</span>
        <span className="ml-auto rounded-full bg-white/15 px-2 py-0.5 text-[10px] font-medium text-white/85">
          Demo &middot; no real money
        </span>
      </div>
      {customer && (
        <div className="relative mt-3 flex items-center gap-3">
          <Link href="/" className="flex min-w-0 flex-1 items-center gap-3 rounded-2xl transition hover:bg-white/10">
            <span className="grid h-10 w-10 place-items-center rounded-full bg-white/20 text-sm font-bold ring-2 ring-white/40">
              {initials(customer.name)}
            </span>
            <span className="min-w-0">
              <span className="block truncate text-[15px] font-semibold leading-tight">{customer.name}</span>
              <span className="block text-xs text-white/75">
                {customer.number}
                <span className="ml-1 rounded-full bg-white/20 px-1.5 py-px text-[10px] font-medium">Switch</span>
              </span>
            </span>
          </Link>
          <div className="text-right">
            <span className="block text-[10px] uppercase tracking-widest text-white/70">Balance</span>
            <span className="block text-base font-bold tabular-nums">{formatMoney(customer.balance_poisha)}</span>
          </div>
          <Link href="/settings" aria-label="Settings" className="grid h-9 w-9 place-items-center rounded-full bg-white/15 transition hover:bg-white/25">
            <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
              <path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1" />
              <circle cx="15" cy="6" r="2" />
              <circle cx="9" cy="12" r="2" />
              <circle cx="17" cy="18" r="2" />
            </svg>
          </Link>
        </div>
      )}
      {failed && <p className="relative mt-3 text-xs text-white/80">Could not load your account.</p>}
    </header>
  );
}
