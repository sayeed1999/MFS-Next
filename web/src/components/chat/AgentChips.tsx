"use client";

import { useEffect, useState } from "react";
import { listCustomers } from "@/lib/api/client";
import type { Agent } from "@/lib/api/types";
import { formatNumber } from "@/lib/format";
import { logger } from "@/lib/logger";

/** The demo agents (GET /v1/customers), loaded once when `enabled` first turns on. Empty until loaded or on error. */
export function useAgents(enabled: boolean): Agent[] {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [asked, setAsked] = useState(false);
  if (enabled && !asked) setAsked(true);

  useEffect(() => {
    if (!asked) return;
    let live = true;
    listCustomers()
      .then((list) => live && setAgents(list.agents))
      // Chips still work without numbers: they fall back to plain pills.
      .catch(() => logger.warn("agents not loaded for chips"));
    return () => {
      live = false;
    };
  }, [asked]);

  return agents;
}

interface Props {
  text: string;
  agent: Agent | undefined;
  index: number;
  disabled: boolean;
  baseDelay: number;
  onSend: (text: string) => void;
}

/** Design screen 12: an agent suggestion as a row with its number. Sends the chip text. */
export function AgentChip({ text, agent, index, disabled, baseDelay, onSend }: Props) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={() => onSend(text)}
      className="chip rise flex w-full items-center gap-3 rounded-2xl bg-white px-3 py-2 text-left shadow-sm ring-1 ring-bk-200 disabled:opacity-60 dark:bg-white/5 dark:ring-bk-500/40"
      style={{ animationDelay: `${baseDelay + 0.2 + index * 0.1}s` }}
    >
      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-bk-50 text-bk-600 dark:bg-bk-500/15 dark:text-bk-200">
        <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M3 9l1.5-5h15L21 9M4 9v11h16V9M3 9h18M9 20v-6h6v6" />
        </svg>
      </span>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-semibold">{agent?.name ?? text}</span>
        <span className="block text-xs text-slate-500 dark:text-slate-400">
          {agent ? `Agent ${formatNumber(agent.number)}` : "Agent"}
        </span>
      </span>
      <svg viewBox="0 0 24 24" className="h-4 w-4 text-bk-500" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M9 6l6 6-6 6" />
      </svg>
    </button>
  );
}

/** Finds the agent a chip names: by name (case-insensitive) or by number. */
export function matchAgent(agents: Agent[], text: string): Agent | undefined {
  const t = text.trim().toLowerCase();
  const digits = t.replace(/[\s-]/g, "");
  return agents.find((a) => a.name.toLowerCase() === t || a.number === digits);
}
