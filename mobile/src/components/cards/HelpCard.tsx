import type { ReactNode } from "react";
import { Pressable, Text, View } from "react-native";
import { Glyph, PhoneIcon, WalletIcon } from "@/components/icons";
import type { HelpCard as HelpCardData } from "@/lib/api/types";
import { CardFrame, CardNote, CardText } from "./CardFrame";
import type { CardProps } from "./types";

// Look per action from design screen 19 (action keys from contracts/ai.md).
const LOOK: Record<string, { tile: string; icon: ReactNode }> = {
  view_balance: { tile: "bg-bk-500", icon: <WalletIcon /> },
  send_money: { tile: "bg-fuchsia-600", icon: <Glyph char="➤" className="text-sm text-white" /> },
  cash_out: { tile: "bg-rose-500", icon: <Glyph char="⌂" className="text-base text-white" /> },
  mobile_recharge: { tile: "bg-violet-600", icon: <PhoneIcon /> },
};
const FALLBACK = { tile: "bg-slate-500", icon: <Glyph char="i" className="text-base text-white" /> };

/** Design screen 19: the 4 actions, one example each; tapping an example sends it (mirrors web HelpCard). */
export function HelpCard({ card, text, onSend, busy }: CardProps<HelpCardData>) {
  return (
    <CardFrame>
      <CardText text={text} />
      <View className="gap-1.5 px-2 pb-2">
        {card.actions.map((a) => {
          const look = LOOK[a.action] ?? FALLBACK;
          return (
            <Pressable
              key={a.action}
              accessibilityRole="button"
              accessibilityLabel={`${a.label}. Example: ${a.example}`}
              disabled={busy}
              onPress={() => onSend(a.example)}
              className={`flex-row items-center gap-3 rounded-xl px-2 py-2 active:bg-bk-50 ${busy ? "opacity-60" : ""}`}
            >
              <View className={`h-9 w-9 shrink-0 items-center justify-center rounded-xl ${look.tile}`}>{look.icon}</View>
              <View className="min-w-0 flex-1">
                <Text className="text-[13px] font-semibold text-ink">{a.label}</Text>
                <Text className="text-xs text-bk-600">“{a.example}”</Text>
              </View>
            </Pressable>
          );
        })}
      </View>
      <CardNote>
        Things like paying bills, adding money, or merchant payments aren’t available yet. You can say “cancel” at any time.
      </CardNote>
    </CardFrame>
  );
}
