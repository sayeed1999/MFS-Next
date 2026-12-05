import { Pressable, View } from "react-native";

interface Props {
  on: boolean;
  label: string;
  busy: boolean;
  disabled: boolean;
  onToggle: () => void;
}

/** On/off switch from design screen 16 (mirrors web/src/components/settings/Toggle.tsx). */
export function Toggle({ on, label, busy, disabled, onToggle }: Props) {
  return (
    <Pressable
      accessibilityRole="switch"
      accessibilityLabel={label}
      accessibilityState={{ checked: on, disabled, busy }}
      disabled={disabled}
      onPress={onToggle}
      hitSlop={8}
      className={`relative h-7 w-12 shrink-0 rounded-full ${on ? "bg-bk-500 active:bg-bk-600" : "bg-slate-300 active:bg-slate-400"} ${
        busy ? "opacity-60" : ""
      }`}
    >
      <View className={`absolute top-1 h-5 w-5 rounded-full bg-white shadow ${on ? "left-6" : "left-1"}`} />
    </Pressable>
  );
}
