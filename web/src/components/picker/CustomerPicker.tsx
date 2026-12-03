"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { createConversation, listCustomers, resetDemo } from "@/lib/api/client";
import type { CustomerList, DemoCustomer } from "@/lib/api/types";
import { errorText } from "@/lib/errors";
import { formatNumber } from "@/lib/format";
import { clearCustomerId, getCustomerId, setConversationId, setCustomerId, subscribeSession } from "@/lib/session";
import { ConfirmDialog } from "../ConfirmDialog";
import { CustomerRow } from "./CustomerRow";


function ResetIcon({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
      <path d="M3 3v5h5" />
    </svg>
  );
}

function ListSkeleton() {
  return (
    <ul className="space-y-2" aria-label="Loading demo customers">
      {Array.from({ length: 6 }, (_, i) => (
        <li key={i} className="flex items-center gap-3 rounded-2xl bg-white px-3 py-2.5 ring-1 ring-black/5 dark:bg-[#1A1320] dark:ring-white/10">
          <span className="h-10 w-10 animate-pulse rounded-full bg-slate-200 dark:bg-white/10" />
          <span className="flex-1 space-y-1.5">
            <span className="block h-3.5 w-32 animate-pulse rounded bg-slate-200 dark:bg-white/10" />
            <span className="block h-3 w-40 animate-pulse rounded bg-slate-100 dark:bg-white/5" />
          </span>
        </li>
      ))}
    </ul>
  );
}

export function CustomerPicker() {
  const router = useRouter();
  const storedId = useSyncExternalStore(subscribeSession, getCustomerId, () => null);
  const [data, setData] = useState<CustomerList | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [picking, setPicking] = useState<string | null>(null);
  const [pickError, setPickError] = useState<string | null>(null);
  const [confirmReset, setConfirmReset] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [resetError, setResetError] = useState<string | null>(null);

  const load = useCallback(
    () =>
      listCustomers()
        .then((d) => {
          setData(d);
          setLoadError(null);
        })
        .catch((e: unknown) => setLoadError(errorText(e))),
    [],
  );

  useEffect(() => {
    load();
  }, [load]);

  function retry() {
    setLoadError(null);
    setData(null);
    load();
  }

  async function pick(c: DemoCustomer) {
    setPicking(c.customer_id);
    setPickError(null);
    try {
      // A new conversation every time: switching drops any unfinished action (R-02).
      const reply = await createConversation(c.customer_id);
      setCustomerId(c.customer_id);
      setConversationId(reply.conversation_id);
      router.push("/chat");
    } catch (e) {
      setPickError(errorText(e));
      setPicking(null);
    }
  }

  async function reset() {
    setResetting(true);
    setResetError(null);
    try {
      await resetDemo();
      clearCustomerId();
      setConfirmReset(false);
      setData(null);
      await load();
    } catch (e) {
      setResetError(errorText(e));
    } finally {
      setResetting(false);
    }
  }

  const customers = data?.customers ?? [];
  const agents = data?.agents ?? [];

  return (
    <>
      <header className="relative shrink-0 overflow-hidden bg-gradient-to-br from-bk-500 via-bk-600 to-[#6E0839] px-5 pb-8 pt-8 text-white">
        <div className="orbit pointer-events-none absolute -right-16 -top-20 h-56 w-56 rounded-full bg-[conic-gradient(from_0deg,rgba(255,255,255,.25),transparent,rgba(255,255,255,.18),transparent)]" />
        <div className="pointer-events-none absolute -bottom-24 -left-10 h-48 w-48 rounded-full bg-fuchsia-400/30 blur-3xl" />
        <div className="relative flex items-center gap-2.5">
          <svg viewBox="0 0 32 32" className="h-9 w-9 shrink-0 drop-shadow-lg" aria-hidden="true">
            <rect width="32" height="32" rx="9" fill="#fff" />
            <path d="M8.5 22.5v-13l9 13v-13" fill="none" stroke="#E2136E" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
            <path d="M21.5 11.5L26 16l-4.5 4.5" fill="none" stroke="#8B5CF6" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <span className="leading-tight">
            <span className="block text-lg font-bold tracking-tight">MFS Next</span>
            <span className="block text-[11px] font-medium text-white/75">Next-Generation MFS</span>
          </span>
          <span className="ml-auto rounded-full bg-white/20 px-2.5 py-1 text-[11px] font-medium backdrop-blur">Demo &middot; no real money</span>
        </div>
        <h1 className="rise relative mt-6 text-[26px] font-bold leading-tight" style={{ animationDelay: ".1s" }}>
          Who are you today?
        </h1>
        <p className="rise relative mt-1.5 text-sm text-white/80" style={{ animationDelay: ".2s" }}>
          Pick a demo customer to start chatting. Switching later cancels any unfinished action and starts a new chat.
        </p>
      </header>

      <main className="-mt-4 flex-1 overflow-y-auto rounded-t-[28px] bg-[#FBF6F9] px-4 pb-4 pt-5 dark:bg-[#0F0B12]">
        <div className="mb-3 flex items-center justify-between px-1">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            {data ? `${customers.length} demo customers` : "Demo customers"}
          </h2>
          {customers[0] && (
            <span className="rounded-full bg-bk-50 px-2 py-0.5 text-[11px] font-semibold text-bk-600 dark:bg-bk-500/15 dark:text-bk-200">
              Demo PIN {customers[0].demo_pin}
            </span>
          )}
        </div>

        {pickError && (
          <p role="alert" className="mb-3 rounded-2xl bg-rose-50 px-4 py-3 text-sm text-rose-700 ring-1 ring-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:ring-rose-500/30">
            {pickError}
          </p>
        )}

        {loadError ? (
          <div role="alert" className="rounded-2xl bg-white p-5 text-center ring-1 ring-black/5 dark:bg-[#1A1320] dark:ring-white/10">
            <p className="text-sm font-semibold">{loadError}</p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">The demo customers could not be loaded.</p>
            <button type="button" onClick={retry} className="mt-4 rounded-full bg-bk-500 px-5 py-2 text-sm font-semibold text-white transition hover:bg-bk-600">
              Try again
            </button>
          </div>
        ) : !data ? (
          <ListSkeleton />
        ) : customers.length === 0 ? (
          <p className="rounded-2xl bg-white p-5 text-center text-sm text-slate-500 ring-1 ring-black/5 dark:bg-[#1A1320] dark:text-slate-400 dark:ring-white/10">
            No demo customers yet. Reset the demo to load them.
          </p>
        ) : (
          <ul className="space-y-2">
            {customers.map((c, i) => (
              <CustomerRow
                key={c.customer_id}
                customer={c}
                index={i}
                current={c.customer_id === storedId}
                busy={picking === c.customer_id}
                disabled={picking !== null}
                onPick={() => pick(c)}
              />
            ))}
          </ul>
        )}

        {data && agents.length > 0 && (
          <>
            <h2 className="mb-2 mt-6 px-1 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              {agents.length} demo agents (cash-out points)
            </h2>
            <ul className="divide-y divide-black/5 overflow-hidden rounded-2xl bg-white text-sm ring-1 ring-black/5 dark:divide-white/10 dark:bg-[#1A1320] dark:ring-white/10">
              {agents.map((a) => (
                <li key={a.agent_id} className="flex items-center justify-between px-4 py-2.5">
                  <span className="font-medium">{a.name}</span>
                  <span className="tabular-nums text-slate-500 dark:text-slate-400">{formatNumber(a.number)}</span>
                </li>
              ))}
            </ul>
          </>
        )}

        <button
          type="button"
          onClick={() => {
            setResetError(null);
            setConfirmReset(true);
          }}
          className="mt-6 flex w-full items-center justify-center gap-2 rounded-2xl border border-dashed border-bk-400/60 px-4 py-3 text-sm font-semibold text-bk-600 transition hover:bg-bk-50 dark:text-bk-200 dark:hover:bg-bk-500/10"
        >
          <ResetIcon />
          Reset demo to fresh start
        </button>
      </main>

      {confirmReset && (
        <ConfirmDialog
          title="Reset the demo?"
          icon={<ResetIcon className="h-7 w-7" />}
          body={
            <p className="mt-2 text-center text-[13px] leading-relaxed text-slate-600 dark:text-slate-300">
              Every balance, transaction, and auto-approve setting goes back to the fresh start. Open chats are closed. No real money is involved.
            </p>
          }
          cancelLabel="Keep as is"
          confirmLabel="Reset demo"
          busy={resetting}
          error={resetError}
          onCancel={() => setConfirmReset(false)}
          onConfirm={reset}
        />
      )}
    </>
  );
}
