import { Text, View } from "react-native";
import { LockIcon } from "@/components/icons";
import type { PinRequestCard as PinRequestCardData } from "@/lib/api/types";
import type { CardProps } from "./types";

export function triesText(n: number): string {
  return n === 1 ? "1 try left" : `${n} tries left`;
}

/** The chat side of a PIN request (mirrors web PinRequestCard); the PIN itself is typed in the PIN sheet. */
export function PinRequestCard({ card, text }: CardProps<PinRequestCardData>) {
  const wrong = card.tries_left < 3;
  return (
    <View className="max-w-[80%] shrink rounded-2xl rounded-bl-md border border-black/5 bg-white px-3.5 py-2.5 shadow-sm">
      <View className={`mb-1 flex-row items-center gap-1.5 self-start rounded-full px-2 py-0.5 ${wrong ? "bg-red-50" : "bg-bk-50"}`}>
        <LockIcon size={11} color={wrong ? "#B91C1C" : "#C70F60"} />
        <Text className={`text-[11px] font-semibold ${wrong ? "text-red-700" : "text-bk-600"}`}>PIN needed · {triesText(card.tries_left)}</Text>
      </View>
      <Text className="text-[14px] leading-snug text-ink">{text || "Enter your PIN in the PIN pad to authorise."}</Text>
    </View>
  );
}
