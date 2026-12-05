import type { ReactNode } from "react";
import { Text, View } from "react-native";
import { Glyph, PhoneIcon } from "@/components/icons";
import type { TransactionItem, TransactionsCard as TransactionsCardData } from "@/lib/api/types";
import { formatNumber, formatShortDateTime } from "@/lib/format";
import { formatMoney } from "@/lib/money";
import { CardFrame, CardNote, CardText } from "./CardFrame";
import type { CardProps } from "./types";

const IN_ICON = <Glyph char="↙" className="text-base text-emerald-600" />;
const OUT_ICON = <Glyph char="↗" className="text-base text-bk-600" />;
const OUT_TILE = "bg-bk-50";

function describe(t: TransactionItem): { title: string; icon: ReactNode; tile: string } {
  const who = t.counterparty_name ?? formatNumber(t.counterparty_number);
  if (t.direction === "in") return { title: `Received from ${who}`, icon: IN_ICON, tile: "bg-emerald-100" };
  if (t.kind === "cash_out") return { title: `Cash out · ${who}`, icon: OUT_ICON, tile: OUT_TILE };
  if (t.kind === "mobile_recharge") {
    return {
      title: `Recharge · ${t.operator ?? formatNumber(t.counterparty_number)}`,
      icon: <PhoneIcon color="#7C3AED" />,
      tile: "bg-violet-100",
    };
  }
  return { title: `Sent to ${who}`, icon: OUT_ICON, tile: OUT_TILE };
}

function newestFirst(items: TransactionItem[]): TransactionItem[] {
  return [...items].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
}

function Row({ t, first }: { t: TransactionItem; first: boolean }) {
  const d = describe(t);
  const incoming = t.direction === "in";
  return (
    <View
      accessibilityLabel={`${d.title}, ${incoming ? "plus" : "minus"} ${formatMoney(t.amount_poisha)}`}
      className={`flex-row items-center gap-3 px-4 py-2.5 ${first ? "" : "border-t border-black/5"}`}
    >
      <View className={`h-8 w-8 shrink-0 items-center justify-center rounded-full ${d.tile}`}>{d.icon}</View>
      <View className="min-w-0 flex-1">
        <Text className="text-[13px] font-semibold text-ink">{d.title}</Text>
        <Text className="text-[11px] text-slate-500">
          {formatNumber(t.counterparty_number)} · {formatShortDateTime(t.created_at)}
        </Text>
      </View>
      <View className="max-w-[45%] shrink-0 items-end">
        <Text
          className={`text-right text-[13px] font-semibold ${incoming ? "text-emerald-600" : "text-ink"}`}
          style={{ fontVariant: ["tabular-nums"] }}
        >
          {incoming ? "+" : "-"}
          {formatMoney(t.amount_poisha)}
        </Text>
        <Text className="text-right text-[10px] text-slate-400">Fee {formatMoney(t.fee_poisha)}</Text>
      </View>
    </View>
  );
}

/** Design screen 04: money in green with "+", everything else is money out (mirrors web TransactionsCard). */
export function TransactionsCard({ card, text }: CardProps<TransactionsCardData>) {
  const items = newestFirst(card.items);
  return (
    <CardFrame>
      <CardText text={text} />
      {items.length === 0 ? (
        <Text className="px-4 pb-3 pt-1 text-[13px] text-slate-500">No transactions yet.</Text>
      ) : (
        <View>
          {items.map((t, i) => (
            <Row key={t.transaction_code} t={t} first={i === 0} />
          ))}
        </View>
      )}
      {card.capped ? <CardNote>Showing the last {items.length}, the most I can show.</CardNote> : null}
    </CardFrame>
  );
}
