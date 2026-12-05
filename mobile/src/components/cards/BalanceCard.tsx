import { Text, View } from "react-native";
import type { BalanceCard as BalanceCardData } from "@/lib/api/types";
import { formatDateTime } from "@/lib/format";
import { formatMoney } from "@/lib/money";
import { CardFrame, CardText } from "./CardFrame";
import type { CardProps } from "./types";

/** Design screen 03 (mirrors web BalanceCard). */
export function BalanceCard({ card, text }: CardProps<BalanceCardData>) {
  return (
    <CardFrame width="md">
      <View className="relative overflow-hidden bg-bk-500 px-4 py-4">
        <View pointerEvents="none" className="absolute -right-6 -top-8 h-24 w-24 rounded-full bg-white/15" />
        <View pointerEvents="none" className="absolute -bottom-10 -left-6 h-20 w-20 rounded-full bg-fuchsia-700/30" />
        <Text className="text-[11px] font-semibold uppercase tracking-wider text-white/75">Available balance</Text>
        <Text className="mt-1 text-3xl font-bold text-white" style={{ fontVariant: ["tabular-nums"] }}>
          {formatMoney(card.balance_poisha)}
        </Text>
        <Text className="mt-1 text-xs text-white/75">Checked at {formatDateTime(card.checked_at)}</Text>
      </View>
      <CardText text={text} className="px-4 py-3" />
    </CardFrame>
  );
}
