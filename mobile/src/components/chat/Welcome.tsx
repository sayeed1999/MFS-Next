import type { ReactNode } from "react";
import { Pressable, ScrollView, Text, View } from "react-native";
import { Glyph, PhoneIcon, WalletIcon } from "@/components/icons";
import { firstName, greeting } from "@/lib/format";
import { Appear } from "./Appear";

// Top questions from design screen 02 / T-13 (same texts as web Welcome).
const TOP: { text: string; hint: string; tile: string; icon: ReactNode }[] = [
  { text: "What's my balance?", hint: "Instant, no PIN needed", tile: "bg-bk-500 shadow-bk-500/30", icon: <WalletIcon /> },
  { text: "Send money", hint: "You choose who and how much", tile: "bg-fuchsia-600 shadow-fuchsia-500/30", icon: <Glyph char="➤" className="text-base text-white" /> },
  { text: "Recharge my phone", hint: "Uses your own number", tile: "bg-violet-600 shadow-violet-500/30", icon: <PhoneIcon /> },
];
export const HELP_QUESTION = "What can you do?";

interface Props {
  name: string;
  disabled: boolean;
  onSend: (text: string) => void;
}

/** The glowing spark orb at the top of screen 02. */
function Orb() {
  return (
    <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants" className="h-24 w-24 items-center justify-center self-center">
      <View className="absolute -inset-3 rounded-full bg-bk-400/20" />
      <View className="absolute inset-0 rounded-full border-[3px] border-bk-400" />
      <View className="h-[78px] w-[78px] items-center justify-center rounded-full bg-bk-500 shadow-xl shadow-bk-500/40">
        <Text className="text-[34px] leading-none text-white">✦</Text>
      </View>
      <View className="absolute -right-2 top-1 h-2 w-2 rounded-full bg-bk-400" />
      <View className="absolute -left-3 bottom-4 h-1.5 w-1.5 rounded-full bg-violet-400" />
    </View>
  );
}

/** Design screen 02: shown while the conversation has no messages (mirrors web Welcome). */
export function Welcome({ name, disabled, onSend }: Props) {
  return (
    <ScrollView
      className="flex-1"
      contentContainerStyle={{ paddingHorizontal: 20, paddingTop: 28, paddingBottom: 12 }}
      keyboardShouldPersistTaps="handled"
      keyboardDismissMode="on-drag"
      alwaysBounceHorizontal={false}
    >
      <View pointerEvents="none" className="absolute left-1/2 top-4 -ml-32 h-64 w-64 rounded-full bg-bk-400/10" />

      <Appear from="up" delay={0.05}>
        <Orb />
      </Appear>

      <Appear from="up" delay={0.15}>
        <Text accessibilityRole="header" className="mt-6 text-center text-[26px] font-bold leading-tight tracking-tight text-ink">
          {greeting()}, <Text className="text-bk-500">{firstName(name)}</Text>
        </Text>
      </Appear>
      <Appear from="up" delay={0.25}>
        <Text className="mx-auto mt-2 max-w-[290px] text-center text-sm leading-relaxed text-slate-500">
          Just tell me what you need. I can check your balance, send money, cash out, or recharge a phone.
        </Text>
      </Appear>

      <Appear from="up" delay={0.35}>
        <View className="mt-7 flex-row items-center gap-2 px-1">
          <Glyph char="✦" className="text-[13px] text-bk-500" />
          <Text accessibilityRole="header" className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Top questions
          </Text>
        </View>
      </Appear>

      <View className="mt-3 gap-3">
        {TOP.map((q, i) => (
          <Appear key={q.text} from="up" delay={0.5 + i * 0.15}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={q.text}
              accessibilityHint={q.hint}
              disabled={disabled}
              onPress={() => onSend(q.text)}
              className={`rounded-2xl border border-bk-200 bg-white shadow-lg shadow-bk-500/10 active:scale-[0.98] active:bg-bk-50 ${disabled ? "opacity-60" : ""}`}
            >
              <View className="flex-row items-center gap-3 px-4 py-3.5">
                <View className={`h-11 w-11 shrink-0 items-center justify-center rounded-xl shadow-md ${q.tile}`}>{q.icon}</View>
                <View className="min-w-0 flex-1">
                  <Text className="text-[15px] font-semibold text-ink">{q.text}</Text>
                  <Text className="text-xs text-slate-500">{q.hint}</Text>
                </View>
                <Glyph char="→" className="text-lg text-bk-500" />
              </View>
            </Pressable>
          </Appear>
        ))}
      </View>

      <Appear from="up" delay={0.95} style={{ alignSelf: "center" }}>
        <Pressable
          accessibilityRole="button"
          disabled={disabled}
          onPress={() => onSend(HELP_QUESTION)}
          className={`mt-5 flex-row items-center gap-1.5 rounded-full px-3 py-1.5 active:bg-bk-50 ${disabled ? "opacity-60" : ""}`}
        >
          <View className="h-4 w-4 items-center justify-center rounded-full border-[1.5px] border-bk-600">
            <Text className="text-[10px] font-bold leading-none text-bk-600">?</Text>
          </View>
          <Text className="text-sm font-medium text-bk-600">{HELP_QUESTION}</Text>
        </Pressable>
      </Appear>
    </ScrollView>
  );
}
