import type { ReactNode } from "react";
import { Text, View } from "react-native";
import { Glyph, PersonIcon, PhoneIcon } from "@/components/icons";
import type { Counterparty, SummaryCard as SummaryCardData } from "@/lib/api/types";
import { formatNumber } from "@/lib/format";
import { formatMoney } from "@/lib/money";
import { actionLabel } from "./action-info";
import type { CardProps } from "./types";

const NUM = { fontVariant: ["tabular-nums" as const] };

interface Variant {
  /** Icon tile in the header (solid colours stand in for the web gradients). */
  tile: string;
  tileIcon: ReactNode;
  band: string;
  labelColor: string;
  /** Big number in the header: what the customer pays (cash out shows the total). */
  headline: (c: SummaryCardData) => number;
  feeLabel: string;
}

const SEND: Variant = {
  tile: "rounded-full border-4 border-white bg-sky-500",
  tileIcon: <PersonIcon size={18} />,
  band: "bg-bk-50",
  labelColor: "text-bk-600",
  headline: (c) => c.amount_poisha,
  feeLabel: "Fee",
};

// Design screens 07 (send money), 13 (cash out), 15 (mobile recharge); T-25 uses the last two.
const VARIANTS: Record<string, Variant> = {
  send_money: SEND,
  cash_out: {
    tile: "rounded-xl bg-bk-500",
    tileIcon: <Glyph char="⌂" className="text-xl text-white" />,
    band: "bg-bk-50",
    labelColor: "text-bk-600",
    headline: (c) => c.total_poisha,
    feeLabel: "Fee (1.85%)",
  },
  mobile_recharge: {
    tile: "rounded-xl bg-violet-500",
    tileIcon: <PhoneIcon />,
    band: "bg-violet-50",
    labelColor: "text-violet-600",
    headline: (c) => c.amount_poisha,
    feeLabel: "Fee",
  },
};

function Row({ label, strong, children }: { label: string; strong?: boolean; children: ReactNode }) {
  return (
    <View className="flex-row items-start justify-between gap-3">
      <Text className={`text-[13px] ${strong ? "font-semibold text-ink" : "text-slate-500"}`}>{label}</Text>
      <View className="shrink items-end">{children}</View>
    </View>
  );
}

function Value({ children, strong, medium }: { children: ReactNode; strong?: boolean; medium?: boolean }) {
  return (
    <Text className={`text-right text-[13px] text-ink ${strong ? "font-semibold" : medium ? "font-medium" : ""}`} style={NUM}>
      {children}
    </Text>
  );
}

const Sub = ({ children }: { children: ReactNode }) => <Text className="text-right text-xs text-slate-500">{children}</Text>;

/** Counterparty rows: "To" (send), "Agent" (cash out), or "Number" + "Operator" (recharge). */
function PartyRows({ action, party, own }: { action: string; party: Counterparty; own: boolean }) {
  if (action === "mobile_recharge") {
    return (
      <>
        <Row label="Number">
          <Value medium>{formatNumber(party.number)}</Value>
          {own ? <Sub>Your own number</Sub> : null}
        </Row>
        <Row label="Operator">
          <Value>{party.operator ?? "Unknown"}</Value>
        </Row>
      </>
    );
  }
  return (
    <Row label={action === "cash_out" ? "Agent" : "To"}>
      {party.name ? (
        <>
          <Value medium>{party.name}</Value>
          <Sub>{formatNumber(party.number)}</Sub>
        </>
      ) : (
        <Value medium>{formatNumber(party.number)}</Value>
      )}
    </Row>
  );
}

function who(party: Counterparty): string {
  const num = formatNumber(party.number);
  if (party.name) return `${party.name} (${num})`;
  return party.operator ? `${num} (${party.operator})` : num;
}

/** One sentence for the confirm-skipped bubble (design 18). */
function sentence(c: SummaryCardData): string {
  const fee = c.fee_poisha === 0 ? "no fee" : `fee ${formatMoney(c.fee_poisha)}, total ${formatMoney(c.total_poisha)}`;
  const amount = formatMoney(c.amount_poisha);
  if (c.action === "cash_out") return `Cashing out ${amount} at ${who(c.counterparty)}, ${fee}.`;
  if (c.action === "mobile_recharge") return `Recharging ${amount} to ${who(c.counterparty)}, ${fee}.`;
  return `Sending ${amount} to ${who(c.counterparty)}, ${fee}.`;
}

/**
 * Confirmation summary (R-05; mirrors web SummaryCard), generic over `action`.
 * With `confirm_skipped` it is the auto-approve bubble with the "Confirm skipped" badge (R-10, design 18).
 */
export function SummaryCard({ card, text, customerNumber }: CardProps<SummaryCardData>) {
  if (card.confirm_skipped) {
    return (
      <View className="max-w-[80%] shrink rounded-2xl rounded-bl-md border border-black/5 bg-white px-3.5 py-3 shadow-sm">
        <View className="mb-1.5 flex-row items-center gap-1 self-start rounded-full bg-bk-500 px-2 py-0.5">
          <Glyph char="ϟ" className="text-[12px] text-white" />
          <Text className="text-[10.5px] font-semibold text-white">Confirm skipped</Text>
        </View>
        <Text className="text-[14px] font-medium leading-snug text-ink">{sentence(card)}</Text>
        <Text className="mt-0.5 text-xs text-slate-500">
          Balance after: <Text style={NUM}>{formatMoney(card.balance_after_poisha)}</Text>
        </Text>
        {text ? <Text className="mt-1.5 text-[14px] leading-snug text-ink">{text}</Text> : null}
      </View>
    );
  }

  const v = VARIANTS[card.action] ?? SEND;
  const own = customerNumber !== null && card.counterparty.number === customerNumber;
  return (
    <View className="w-[82%] overflow-hidden rounded-2xl rounded-bl-md border border-black/5 bg-white shadow-lg shadow-bk-500/10">
      <View className={`flex-row items-center gap-3 border-b border-black/5 px-4 py-3 ${v.band}`}>
        <View accessibilityElementsHidden importantForAccessibility="no" className={`h-10 w-10 shrink-0 items-center justify-center ${v.tile}`}>
          {v.tileIcon}
        </View>
        <View className="flex-1">
          <Text className={`text-[11px] font-semibold uppercase tracking-wider ${v.labelColor}`}>{actionLabel(card.action)}</Text>
          <Text className="text-2xl font-bold text-ink" style={NUM}>
            {formatMoney(v.headline(card))}
          </Text>
        </View>
      </View>
      <View className="gap-1.5 px-4 py-3">
        <PartyRows action={card.action} party={card.counterparty} own={own} />
        <Row label="Amount">
          <Value>{formatMoney(card.amount_poisha)}</Value>
        </Row>
        <Row label={v.feeLabel}>
          <Value>{formatMoney(card.fee_poisha)}</Value>
        </Row>
        <Row label="Total" strong>
          <Value strong>{formatMoney(card.total_poisha)}</Value>
        </Row>
        <Row label="Balance after">
          <Value>{formatMoney(card.balance_after_poisha)}</Value>
        </Row>
      </View>
      {text ? (
        <View className="border-t border-black/5 px-4 py-3">
          <Text className="text-[14px] font-semibold leading-snug text-ink">{text}</Text>
        </View>
      ) : null}
    </View>
  );
}
