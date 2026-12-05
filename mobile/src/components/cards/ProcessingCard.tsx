import { useEffect, useState } from "react";
import { ActivityIndicator, Text, View } from "react-native";
import type { ProcessingCard as ProcessingCardData } from "@/lib/api/types";
import { Appear } from "../chat/Appear";
import { STEP_MS } from "./processing";
import type { CardProps } from "./types";

function Result({ failed }: { failed: boolean }) {
  return (
    <Appear from="up" style={{ width: 20, height: 20 }}>
      <View className={`h-5 w-5 items-center justify-center rounded-full ${failed ? "bg-red-500" : "bg-emerald-500"}`}>
        <Text className="text-[11px] font-black leading-none text-white">{failed ? "✕" : "✓"}</Text>
      </View>
    </Appear>
  );
}

/** Design screen 10 (mirrors web ProcessingCard): steps appear one by one, each spinning then resolving; a failed step is red. */
export function ProcessingCard({ card, text }: CardProps<ProcessingCardData>) {
  // tick = how many steps have resolved; step `tick` is the one spinning.
  const [tick, setTick] = useState(0);
  const total = card.steps.length;

  useEffect(() => {
    if (tick >= total) return;
    const t = setTimeout(() => setTick((n) => n + 1), STEP_MS);
    return () => clearTimeout(t);
  }, [tick, total]);

  return (
    <View accessibilityLabel="Processing steps" accessibilityLiveRegion="polite" className="w-[70%] rounded-2xl rounded-bl-md border border-black/5 bg-white px-4 py-3 shadow-sm">
      <View className="gap-2.5">
        {card.steps.map((s, i) => {
          if (i > tick) return null;
          const resolved = i < tick;
          const failed = s.status === "failed";
          const last = i === total - 1;
          const tone = resolved && failed ? "font-semibold text-red-600" : last ? "font-semibold text-ink" : "text-ink";
          return (
            <Appear key={`${i}-${s.label}`} from="up">
              <View
                accessible
                accessibilityLabel={`${s.label}${resolved ? (failed ? ", failed" : ", done") : ""}`}
                className="flex-row items-center gap-2.5"
              >
                <View className="h-5 w-5 items-center justify-center">
                  {resolved ? <Result failed={failed} /> : <ActivityIndicator size="small" color="#E2136E" />}
                </View>
                <Text className={`shrink text-[13px] ${tone}`}>{s.label}</Text>
              </View>
            </Appear>
          );
        })}
      </View>
      {text && tick >= total ? (
        <Appear from="up">
          <Text className="mt-2.5 text-[13px] leading-snug text-ink">{text}</Text>
        </Appear>
      ) : null}
    </View>
  );
}
