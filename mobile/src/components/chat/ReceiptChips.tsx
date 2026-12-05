import { Pressable, Text, View } from "react-native";
import { Glyph } from "@/components/icons";
import { Appear } from "./Appear";

export const SWITCH_CHIP = "Switch customer to see it arrive";
const DONE_CHIP = "Done";

interface Props {
  /** The reply's own suggestions; shown after the two receipt chips, without repeats. */
  suggestions: string[];
  disabled: boolean;
  baseDelay: number;
  onChip: (text: string) => void;
  onDone: () => void;
}

/** Design screen 10 (mirrors web ReceiptChips): "Switch customer to see it arrive" (to the picker) and "Done". */
export function ReceiptChips({ suggestions, disabled, baseDelay, onChip, onDone }: Props) {
  const extra = suggestions.filter((s) => {
    const t = s.trim().toLowerCase();
    return t !== SWITCH_CHIP.toLowerCase() && t !== DONE_CHIP.toLowerCase();
  });
  const delay = (i: number) => baseDelay + 0.2 + i * 0.1;
  const outline = `rounded-full border border-bk-200 bg-white px-4 py-2 shadow-sm active:opacity-80 ${disabled ? "opacity-60" : ""}`;
  return (
    <View accessibilityLabel="Suggested replies" className="flex-row flex-wrap gap-2 px-3 pb-1 pt-2">
      <Appear from="up" delay={delay(0)} style={{ maxWidth: "100%" }}>
        <Pressable
          accessibilityRole="button"
          disabled={disabled}
          onPress={() => onChip(SWITCH_CHIP)}
          className={`flex-row items-center gap-1.5 rounded-full bg-bk-500 px-4 py-2 shadow-lg active:bg-bk-600 ${disabled ? "opacity-60" : ""}`}
        >
          <Glyph char="⇄" className="text-sm text-white" />
          <Text className="shrink text-sm font-semibold text-white">{SWITCH_CHIP}</Text>
        </Pressable>
      </Appear>
      <Appear from="up" delay={delay(1)}>
        <Pressable accessibilityRole="button" disabled={disabled} onPress={onDone} className={outline}>
          <Text className="text-sm font-medium text-bk-600">{DONE_CHIP}</Text>
        </Pressable>
      </Appear>
      {extra.map((s, i) => (
        <Appear key={`${i}-${s}`} from="up" delay={delay(i + 2)} style={{ maxWidth: "100%" }}>
          <Pressable accessibilityRole="button" disabled={disabled} onPress={() => onChip(s)} className={outline}>
            <Text className="shrink text-sm font-medium text-bk-600">{s}</Text>
          </Pressable>
        </Appear>
      ))}
    </View>
  );
}
