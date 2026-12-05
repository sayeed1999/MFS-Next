import { useEffect, useState } from "react";
import { Pressable, Text, View } from "react-native";
import { ChevronRightIcon, Glyph } from "@/components/icons";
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
      .then((list) => {
        if (live) setAgents(list.agents);
      })
      // Chips still work without numbers: they fall back to the chip text with an "Agent" line.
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
  disabled: boolean;
  onSend: (text: string) => void;
}

/**
 * Design screen 12 (mirrors web AgentChips): an agent suggestion as a full-width row with its number.
 * Tapping sends the chip text. The rise-in animation comes from SuggestionChips.
 */
export function AgentChip({ text, agent, disabled, onSend }: Props) {
  const name = agent?.name ?? text;
  const sub = agent ? `Agent ${formatNumber(agent.number)}` : "Agent";
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${name}, ${sub}`}
      disabled={disabled}
      onPress={() => onSend(text)}
      className={`w-full flex-row items-center gap-3 rounded-2xl border border-bk-200 bg-white px-3 py-2 shadow-sm active:opacity-80 ${disabled ? "opacity-60" : ""}`}
    >
      <View className="h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-bk-50">
        <Glyph char="⌂" className="text-base text-bk-600" />
      </View>
      <View className="min-w-0 flex-1">
        <Text numberOfLines={1} className="text-sm font-semibold text-ink">
          {name}
        </Text>
        <Text className="text-xs text-slate-500" style={{ fontVariant: ["tabular-nums"] }}>
          {sub}
        </Text>
      </View>
      <ChevronRightIcon />
    </Pressable>
  );
}

/** Finds the agent a chip names: by name (case-insensitive) or by number. */
export function matchAgent(agents: Agent[], text: string): Agent | undefined {
  const t = text.trim().toLowerCase();
  const digits = t.replace(/[\s-]/g, "");
  return agents.find((a) => a.name.toLowerCase() === t || a.number === digits);
}
