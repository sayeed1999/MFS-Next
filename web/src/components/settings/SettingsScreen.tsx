"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { getSettings, setAutoApprove } from "@/lib/api/client";
import type { Action, Settings } from "@/lib/api/types";
import { errorText } from "@/lib/errors";
import { formatNumber } from "@/lib/format";
import { getCustomerId } from "@/lib/session";
import { useCurrentCustomer } from "@/lib/use-current-customer";
import { AppLogo } from "../AppLogo";
import { ACTIONS } from "./actions";
import { ConsentSheet } from "./ConsentSheet";
import { Toggle } from "./Toggle";

export function SettingsScreen() {
  const { customer, error: customerError } = useCurrentCustomer();
  const [settings, setSettings] = useState<Settings | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState<Action | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [consentFor, setConsentFor] = useState<Action | null>(null);
  const [consentError, setConsentError] = useState<string | null>(null);

  const load = useCallback(() => {
    const id = getCustomerId();
    if (!id) return; // useCurrentCustomer sends us back to the picker
    getSettings(id)
      .then((s) => {
        setSettings(s);
        setLoadError(null);
      })
      .catch((e: unknown) => setLoadError(errorText(e)));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function save(action: Action, enabled: boolean): Promise<string | null> {
    const id = getCustomerId();
    if (!id) return "No customer chosen.";
    setSaving(action);
    try {
      // Turning on carries the consent the user just gave on the sheet; turning off needs none.
      const next = await setAutoApprove(id, action, enabled ? { enabled: true, consent: true } : { enabled: false });
      setSettings(next);
      return null;
    } catch (e) {
      return errorText(e);
    } finally {
      setSaving(null);
    }
  }

  async function toggle(action: Action, on: boolean) {
    setSaveError(null);
    if (!on) {
      setConsentError(null);
      setConsentFor(action);
      return;
    }
    const err = await save(action, false);
    if (err) setSaveError(err);
  }

  async function agree() {
    if (!consentFor) return;
    const err = await save(consentFor, true);
    if (err) setConsentError(err);
    else setConsentFor(null);
  }

  const consentAction = ACTIONS.find((a) => a.key === consentFor);

  return (
    <>
      <header className="relative shrink-0 overflow-hidden bg-gradient-to-br from-bk-500 via-bk-600 to-[#6E0839] px-4 pb-6 pt-5 text-white">
        <div className="pointer-events-none absolute -right-10 -top-16 h-40 w-40 rounded-full bg-white/10 blur-2xl" />
        <div className="relative mb-3 flex items-center gap-2">
          <AppLogo />
          <span className="text-[13px] font-bold tracking-tight">MFS Next</span>
          <span className="ml-auto rounded-full bg-white/15 px-2 py-0.5 text-[10px] font-medium text-white/85">Demo &middot; no real money</span>
        </div>
        <div className="relative flex items-center gap-3">
          <Link href="/chat" aria-label="Back to chat" className="grid h-9 w-9 place-items-center rounded-full bg-white/15 transition hover:bg-white/25">
            <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M15 6l-6 6 6 6" />
            </svg>
          </Link>
          <h1 className="text-lg font-bold">Settings</h1>
          <span className="ml-auto text-right text-xs text-white/80">
            {customer ? (
              <>
                {customer.name}
                <span className="block text-white/60">{formatNumber(customer.number)}</span>
              </>
            ) : (
              customerError ?? ""
            )}
          </span>
        </div>
      </header>

      <main className="-mt-3 flex-1 overflow-y-auto rounded-t-[24px] bg-[#FBF6F9] px-4 pb-6 pt-5 dark:bg-[#0F0B12]">
        <div
          className="rise flex items-start gap-3 rounded-2xl bg-gradient-to-br from-bk-50 to-violet-50 p-4 ring-1 ring-bk-100 dark:from-bk-500/10 dark:to-violet-500/10 dark:ring-bk-500/20"
          style={{ animationDelay: ".05s" }}
        >
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-bk-500 to-fuchsia-600 text-white shadow-md shadow-bk-500/30">
            <svg viewBox="0 0 24 24" className="h-5 w-5" fill="currentColor" aria-hidden="true">
              <path d="M13 2L4 14h7l-1 8 9-12h-7z" />
            </svg>
          </span>
          <div>
            <h2 className="text-[15px] font-bold">Auto-approve direct commands</h2>
            <p className="mt-1 text-[13px] leading-snug text-slate-600 dark:text-slate-300">
              When on, a one-line command with every detail, like{" "}
              <span className="font-medium text-bk-600 dark:text-bk-200">&ldquo;send 50tk to Tania&rdquo;</span>, skips the &ldquo;confirm?&rdquo; step. Your PIN is
              always asked.
            </p>
          </div>
        </div>

        <h3 className="mb-2 mt-6 px-1 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">Actions</h3>

        {saveError && (
          <p role="alert" className="mb-2 rounded-2xl bg-rose-50 px-4 py-2.5 text-[13px] text-rose-700 ring-1 ring-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:ring-rose-500/30">
            {saveError}
          </p>
        )}

        {loadError ? (
          <div role="alert" className="rounded-2xl bg-white p-5 text-center ring-1 ring-black/5 dark:bg-[#1A1320] dark:ring-white/10">
            <p className="text-sm font-semibold">{loadError}</p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Your settings could not be loaded.</p>
            <button type="button" onClick={load} className="mt-4 rounded-full bg-bk-500 px-5 py-2 text-sm font-semibold text-white transition hover:bg-bk-600">
              Try again
            </button>
          </div>
        ) : (
          <ul className="divide-y divide-black/5 overflow-hidden rounded-2xl bg-white ring-1 ring-black/5 dark:divide-white/10 dark:bg-[#1A1320] dark:ring-white/10">
            {ACTIONS.map((a, i) => {
              const on = settings?.auto_approve[a.key] ?? false;
              return (
                <li key={a.key} className="rise flex items-center gap-3 px-4 py-3.5" style={{ animationDelay: `${0.15 + i * 0.07}s` }}>
                  <span className={`grid h-9 w-9 place-items-center rounded-xl ${a.tile}`}>{a.icon}</span>
                  <span className="flex-1">
                    <span className="block text-sm font-semibold">{a.label}</span>
                    <span className="block text-xs text-slate-500 dark:text-slate-400">
                      {!settings ? "Loading..." : on ? "On · direct commands skip confirm" : "Off · always asks to confirm"}
                    </span>
                  </span>
                  <Toggle
                    on={on}
                    label={`Auto-approve ${a.label}`}
                    busy={saving === a.key}
                    disabled={!settings || saving !== null}
                    onToggle={() => toggle(a.key, on)}
                  />
                </li>
              );
            })}
          </ul>
        )}

        <div
          className="rise mt-6 space-y-3 rounded-2xl bg-white p-4 text-[13px] leading-snug ring-1 ring-black/5 dark:bg-[#1A1320] dark:ring-white/10"
          style={{ animationDelay: ".36s" }}
        >
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">How it works</h3>
          <div className="flex gap-2.5">
            <span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-emerald-100 text-[11px] font-bold text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300">&#10003;</span>
            <p>
              <b>Direct command</b> &ldquo;send 50tk to Tania&rdquo; skips confirm when on.
            </p>
          </div>
          <div className="flex gap-2.5">
            <span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-slate-100 text-[11px] font-bold text-slate-600 dark:bg-white/10 dark:text-slate-300">i</span>
            <p>
              <b>Requests</b> like &ldquo;I want to send money&rdquo;, or commands missing a detail, still ask to confirm.
            </p>
          </div>
          <div className="flex gap-2.5">
            <span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-bk-50 text-bk-600 dark:bg-bk-500/15 dark:text-bk-200">
              <svg viewBox="0 0 24 24" className="h-3 w-3" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" aria-hidden="true">
                <rect x="5" y="11" width="14" height="10" rx="2" />
                <path d="M8 11V8a4 4 0 0 1 8 0v3" />
              </svg>
            </span>
            <p>
              Your <b>PIN is always required.</b> Settings are kept separately for each demo customer.
            </p>
          </div>
        </div>
      </main>

      {consentAction && (
        <ConsentSheet
          action={consentAction}
          busy={saving === consentAction.key}
          error={consentError}
          onNotNow={() => setConsentFor(null)}
          onAgree={agree}
        />
      )}
    </>
  );
}
