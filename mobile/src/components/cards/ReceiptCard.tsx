import type { ReactNode } from "react";
import { Text, View } from "react-native";
import type { Counterparty, ReceiptCard as ReceiptCardData } from "@/lib/api/types";
import { formatNumber, formatReceiptDateTime } from "@/lib/format";
import { formatMoney } from "@/lib/money";
import { Appear } from "../chat/Appear";
import { actionLabel } from "./action-info";
import type { CardProps } from "./types";

const NUM = { fontVariant: ["tabular-nums" as const] };

const TITLES: Record<string, string> = {
  send_money: "Money sent",
  cash_out: "Cash out done",
  mobile_recharge: "Recharge done",
};

const PARTY_LABEL: Record<string, string> = { send_money: "To", cash_out: "Agent", mobile_recharge: "Number" };

function party(c: Counterparty): string {
  const num = formatNumber(c.number);
  if (c.name) return `${c.name} · ${num}`;
  return c.operator ? `${num} · ${c.operator}` : num;
}

function Check({ size }: { size: number }) {
  return (
    <Appear from="up">
      <View className="items-center justify-center rounded-full bg-emerald-500 shadow-lg" style={{ width: size, height: size }}>
        <Text accessibilityElementsHidden importantForAccessibility="no" className="font-black leading-none text-white" style={{ fontSize: size * 0.45 }}>
          ✓
        </Text>
      </View>
    </Appear>
  );
}

function Row({ label, strong, mono, children }: { label: string; strong?: boolean; mono?: boolean; children: ReactNode }) {
  return (
    <View className="flex-row items-start justify-between gap-3">
      <Text className={`text-[12.5px] ${strong ? "font-semibold text-ink" : "text-slate-500"}`}>{label}</Text>
      <Text
        className={`shrink text-right text-[12.5px] text-ink ${strong ? "font-semibold" : ""} ${mono ? "font-medium" : ""}`}
        style={mono ? [NUM, { fontFamily: "monospace" }] : NUM}
      >
        {children}
      </Text>
    </View>
  );
}

/** Design screens 10 and 18 (auto-approved), mirrors web ReceiptCard: the completed transaction. */
export function ReceiptCard({ card, text }: CardProps<ReceiptCardData>) {
  const title = TITLES[card.action] ?? "Done";
  const amount = formatMoney(card.amount_poisha);
  const fee = formatMoney(card.fee_poisha);

  const header = card.auto_approved ? (
    <View className="flex-row items-center gap-3 bg-emerald-50 px-4 py-3">
      <Check size={40} />
      <View className="min-w-0 flex-1">
        <Text className="text-sm font-semibold text-emerald-700">{title}</Text>
        <Text className="text-xl font-bold text-ink" style={NUM}>
          {amount}
        </Text>
      </View>
      <View className="rounded-full border border-bk-100 bg-bk-50 px-2 py-0.5">
        <Text className="text-[10.5px] font-semibold text-bk-600">Auto-approved</Text>
      </View>
    </View>
  ) : (
    <View className="items-center bg-emerald-50 px-4 pb-3 pt-4">
      <View className="h-14 w-14 items-center justify-center rounded-full bg-emerald-400/30">
        <Check size={48} />
      </View>
      <Text className="mt-2 text-sm font-semibold text-emerald-700">{title}</Text>
      <Text className="text-2xl font-bold text-ink" style={NUM}>
        {amount}
      </Text>
    </View>
  );

  return (
    <View className="w-[84%] overflow-hidden rounded-2xl rounded-bl-md border border-black/5 bg-white shadow-xl">
      {header}
      <View className="gap-1.5 border-t border-dashed border-black/10 px-4 py-3">
        <Row label="Transaction ID" mono>
          {card.transaction_code}
        </Row>
        <Row label="Action">{actionLabel(card.action)}</Row>
        <Row label={PARTY_LABEL[card.action] ?? "To"}>{party(card.counterparty)}</Row>
        {card.auto_approved ? (
          <Row label="Amount / Fee">
            {amount} / {fee}
          </Row>
        ) : (
          <>
            <Row label="Amount">{amount}</Row>
            <Row label="Fee">{fee}</Row>
          </>
        )}
        <Row label="New balance" strong>
          {formatMoney(card.balance_after_poisha)}
        </Row>
        <Row label="Date and time">{formatReceiptDateTime(card.created_at)}</Row>
      </View>
      {text ? (
        <View className="border-t border-black/5 px-4 py-3">
          <Text className="text-[13px] leading-snug text-ink">{text}</Text>
        </View>
      ) : null}
    </View>
  );
}
