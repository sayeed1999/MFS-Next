import { Pressable, Text, View } from "react-native";
import { ChevronRightIcon } from "@/components/icons";
import type { MatchesCard as MatchesCardData } from "@/lib/api/types";
import { formatNumber, initials } from "@/lib/format";
import { Appear } from "../chat/Appear";
import type { CardProps } from "./types";

const AVATARS = ["bg-sky-500", "bg-amber-500", "bg-emerald-500", "bg-violet-500"];

/** Design screen 21 (mirrors web MatchesCard): one row per matching customer; tapping a row sends that customer's number. */
export function MatchesCard({ card, text, onSend, busy }: CardProps<MatchesCardData>) {
  return (
    <View className="w-[84%] gap-2">
      {text ? (
        <View className="self-start rounded-2xl rounded-bl-md border border-black/5 bg-white px-3.5 py-2.5 shadow-sm">
          <Text className="text-[14px] leading-snug text-ink">{text}</Text>
        </View>
      ) : null}
      <View accessibilityLabel="Matching customers" className="gap-2">
        {card.items.map((m, i) => (
          <Appear key={m.customer_id} from="up" delay={0.2 + i * 0.1}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`${m.name}, ${formatNumber(m.number)}`}
              disabled={busy}
              onPress={() => onSend(m.number)}
              className={`flex-row items-center gap-3 rounded-2xl border border-bk-200 bg-white px-3 py-2.5 shadow-sm active:bg-bk-50 ${busy ? "opacity-60" : ""}`}
            >
              <View className={`h-9 w-9 shrink-0 items-center justify-center rounded-full ${AVATARS[i % AVATARS.length]}`}>
                <Text className="text-xs font-bold text-white">{initials(m.name)}</Text>
              </View>
              <View className="min-w-0 flex-1">
                <Text numberOfLines={1} className="text-sm font-semibold text-ink">
                  {m.name}
                </Text>
                <Text className="text-xs text-slate-500">{formatNumber(m.number)}</Text>
              </View>
              <ChevronRightIcon />
            </Pressable>
          </Appear>
        ))}
      </View>
    </View>
  );
}
