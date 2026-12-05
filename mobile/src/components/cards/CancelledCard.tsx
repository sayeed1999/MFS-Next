import { Text, View } from "react-native";
import type { CancelledCard as CancelledCardData } from "@/lib/api/types";
import type { CardProps } from "./types";

// Same texts as web CancelledCard; generic over `action` (T-25 and T-26 reuse it).
const REASONS: Record<CancelledCardData["reason"], string> = {
  user: "You cancelled it.",
  invalid_details: "Cancelled: the details were not valid after several tries.",
  pin_tries: "Cancelled: too many wrong PIN tries.",
  switched: "Cancelled: you switched to something else.",
  failed: "Cancelled: the transaction could not be completed.",
};

const NOTHING_MOVED: Record<string, string> = {
  send_money: "Nothing was sent.",
  cash_out: "No cash was taken out.",
  mobile_recharge: "No recharge was made.",
};

/** Design screen 11 (mirrors web CancelledCard): the action was dropped and no money moved. */
export function CancelledCard({ card, text }: CardProps<CancelledCardData>) {
  const reason = REASONS[card.reason] ?? "Cancelled.";
  const nothing = `${NOTHING_MOVED[card.action] ?? "No money moved."} Your balance is unchanged.`;
  return (
    <View className="max-w-[80%] shrink rounded-2xl rounded-bl-md border border-black/5 bg-white px-3.5 py-3 shadow-sm">
      <View className="mb-1.5 flex-row items-center gap-1.5 self-start rounded-full bg-slate-100 px-2 py-0.5">
        <Text accessibilityElementsHidden importantForAccessibility="no" className="text-[10px] font-black leading-none text-slate-600">
          ✕
        </Text>
        <Text className="text-[11px] font-semibold text-slate-600">Cancelled</Text>
      </View>
      <Text className="text-[14px] font-medium leading-snug text-ink">{reason}</Text>
      {text ? <Text className="mt-1 text-[14px] leading-snug text-ink">{text}</Text> : null}
      <Text className="mt-1 text-[14px] font-semibold leading-snug text-ink">{nothing}</Text>
    </View>
  );
}
