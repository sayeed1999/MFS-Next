import { Text, View } from "react-native";
import { PersonIcon } from "@/components/icons";
import type { NoAccountCard as NoAccountCardData } from "@/lib/api/types";
import type { CardProps } from "./types";

/** Design screen 20 (mirrors web NoAccountCard): the receiver was not found; nothing was sent. */
export function NoAccountCard({ card, text }: CardProps<NoAccountCardData>) {
  return (
    <View className="max-w-[82%] shrink overflow-hidden rounded-2xl rounded-bl-md border border-amber-200 bg-white shadow-sm">
      <View className="flex-row items-center gap-2.5 bg-amber-50 px-3.5 py-2.5">
        <View accessibilityElementsHidden importantForAccessibility="no" className="h-8 w-8 shrink-0 items-center justify-center rounded-full bg-amber-400">
          <PersonIcon size={16} />
          <Text className="absolute bottom-[3px] right-[4px] text-[10px] font-black leading-none text-white">✕</Text>
        </View>
        <Text accessibilityRole="header" className="shrink text-[14px] font-semibold text-amber-800">
          This receiver has no bkash account
        </Text>
      </View>
      <Text className="px-3.5 py-2.5 text-[14px] leading-snug text-ink">
        {text || `I couldn't find an account for "${card.query}". Nothing was sent.`}
      </Text>
    </View>
  );
}
