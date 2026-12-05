import type { ReactNode } from "react";
import { Pressable, Text, View } from "react-native";
import { Glyph } from "@/components/icons";
import { Appear } from "./Appear";

interface Props {
  suggestions: string[];
  disabled: boolean;
  onSend: (text: string) => void;
  /** Seconds before the first chip rises, e.g. to wait for processing steps. */
  baseDelay?: number;
  /** Optional custom element for a chip (e.g. an agent row, T-25); return null for the default pill. */
  renderChip?: (text: string, index: number) => ReactNode | null;
}

type Kind = "confirm" | "cancel" | "amount" | "plain";

const AMOUNT = /^৳?\s?\d[\d,]*(\.\d+)?\s?(tk|taka)?$/i;

function kindOf(s: string): Kind {
  const t = s.trim().toLowerCase();
  if (t === "confirm" || t === "yes") return "confirm";
  if (t === "cancel" || t === "no" || t === "stop") return "cancel";
  if (AMOUNT.test(t)) return "amount";
  return "plain";
}

const LOOK = {
  primary: { box: "bg-bk-500 shadow-lg shadow-bk-500/30", text: "text-white" },
  outline: { box: "border border-bk-200 bg-white shadow-sm", text: "text-bk-600" },
  muted: { box: "border border-slate-200 bg-white shadow-sm", text: "text-slate-600" },
};

/**
 * Reply chips from the last reply; tapping one sends its text. Styled as in design screens 05 to 07
 * (mirrors web SuggestionChips). They wrap onto new lines instead of scrolling sideways (360 dp).
 */
export function SuggestionChips({ suggestions, disabled, onSend, baseDelay = 0, renderChip }: Props) {
  if (suggestions.length === 0) return null;
  const firstAmount = suggestions.findIndex((s) => kindOf(s) === "amount");
  const custom = renderChip ? suggestions.map((s, i) => renderChip(s, i)) : [];
  const stacked = custom.some(Boolean);

  return (
    <View accessibilityLabel="Suggested replies" className={`px-3 pb-1 pt-2 ${stacked ? "gap-2" : "flex-row flex-wrap gap-2"}`}>
      {suggestions.map((s, i) => {
        const delay = baseDelay + 0.2 + i * 0.1;
        if (custom[i]) {
          return (
            <Appear key={`${i}-${s}`} from="up" delay={delay}>
              {custom[i]}
            </Appear>
          );
        }
        const kind = kindOf(s);
        const amountLabel = kind === "amount" && /^\d/.test(s.trim()) ? `৳${s.trim()}` : s;
        const look = kind === "confirm" || (kind === "amount" && i === firstAmount) ? LOOK.primary : kind === "cancel" ? LOOK.muted : LOOK.outline;
        const shape = kind === "amount" || kind === "confirm" ? "px-5" : "px-4";
        const weight = kind === "amount" || kind === "confirm" ? "font-semibold" : "font-medium";
        return (
          <Appear key={`${i}-${s}`} from="up" delay={delay} style={stacked ? { alignSelf: "flex-start" } : { maxWidth: "100%" }}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={s}
              disabled={disabled}
              onPress={() => onSend(s)}
              className={`flex-row items-center gap-1.5 rounded-full py-2 active:opacity-80 ${shape} ${look.box} ${disabled ? "opacity-60" : ""}`}
            >
              {kind === "confirm" ? <Glyph char="✓" className={`text-sm ${look.text}`} /> : null}
              <Text className={`shrink text-sm ${weight} ${look.text}`} style={kind === "amount" ? { fontVariant: ["tabular-nums"] } : undefined}>
                {kind === "amount" ? amountLabel : s}
              </Text>
            </Pressable>
          </Appear>
        );
      })}
    </View>
  );
}
