import { Pressable, Text, TextInput, View } from "react-native";
import { CHAT_MODE, type ComposerMode, WELCOME_MODE } from "./composer-mode";

export const MAX_MESSAGE = 500;

interface Props {
  variant: "welcome" | "chat";
  value: string;
  onChangeText: (text: string) => void;
  busy: boolean;
  disabled: boolean;
  onSend: (text: string) => void;
  /** Label, placeholder, prefix and keyboard for the current step; defaults by variant. */
  mode?: ComposerMode;
  /** Space below the box: the bottom safe area, or 0 while the keyboard is open. */
  bottomInset: number;
}

/**
 * Message box (mirrors web Composer). The send key or button sends; 1 to 500 characters after trimming
 * (contracts/api.md). The text is owned by the chat so a failed message can be put back.
 */
export function Composer({ variant, value, onChangeText, busy, disabled, onSend, mode, bottomInset }: Props) {
  const trimmed = value.trim();
  const canSend = !busy && !disabled && trimmed.length >= 1 && trimmed.length <= MAX_MESSAGE;
  const welcome = variant === "welcome";
  const m = mode ?? (welcome ? WELCOME_MODE : CHAT_MODE);

  function submit() {
    if (!canSend) return;
    onSend(trimmed);
  }

  return (
    <View
      className={`px-3 pt-2 ${welcome ? "border-t border-black/5 bg-white/90" : ""}`}
      style={{ paddingBottom: bottomInset + 12 }}
    >
      <View className="flex-row justify-between px-3 pb-1">
        <Text nativeID="composer-label" className="text-[11px] font-medium text-slate-500">
          {m.label}
        </Text>
        {value.length > MAX_MESSAGE - 50 ? (
          <Text className={`text-[11px] font-medium ${value.length > MAX_MESSAGE ? "text-rose-600" : "text-slate-500"}`}>
            {value.length}/{MAX_MESSAGE}
          </Text>
        ) : null}
      </View>
      <View
        className={`flex-row items-center gap-2 rounded-full border border-slate-200 py-1.5 pl-4 pr-1.5 ${
          welcome ? "bg-slate-100" : "bg-white shadow-sm"
        }`}
      >
        {m.prefix ? (
          <Text accessibilityElementsHidden importantForAccessibility="no" className="text-sm font-semibold text-bk-500">
            {m.prefix}
          </Text>
        ) : null}
        <TextInput
          accessibilityLabel={m.label}
          accessibilityLabelledBy="composer-label"
          value={value}
          onChangeText={onChangeText}
          editable={!disabled}
          maxLength={MAX_MESSAGE}
          placeholder={m.placeholder}
          placeholderTextColor="#94A3B8"
          keyboardType={m.numeric ? "number-pad" : "default"}
          returnKeyType="send"
          submitBehavior="submit"
          onSubmitEditing={submit}
          autoCorrect={!m.numeric}
          className="min-w-0 flex-1 py-1.5 text-sm text-ink"
        />
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Send"
          accessibilityState={{ disabled: !canSend, busy }}
          disabled={!canSend}
          onPress={submit}
          className={`h-9 w-9 shrink-0 items-center justify-center rounded-full bg-bk-500 shadow-md shadow-bk-500/30 active:bg-bk-600 ${
            canSend ? "" : "opacity-50"
          }`}
        >
          <Text className="text-lg font-bold leading-none text-white">↑</Text>
        </Pressable>
      </View>
      {m.hint ? <Text className="px-3 pt-1 text-[11px] text-slate-400">{m.hint}</Text> : null}
    </View>
  );
}
