import { Text, View } from "react-native";

/** The assistant's round avatar with a spark (mirrors web BotAvatar). */
export function BotAvatar() {
  return (
    <View
      accessibilityElementsHidden
      importantForAccessibility="no"
      className="h-7 w-7 shrink-0 items-center justify-center rounded-full bg-bk-500 shadow-md shadow-bk-500/30"
    >
      <Text className="text-[13px] leading-none text-white">✦</Text>
    </View>
  );
}
