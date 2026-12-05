import { Text, View } from "react-native";
import { AppLogo } from "./AppLogo";

/** Top row of every in-app header: logo, "MFS Next", demo pill. */
export function HeaderBrand() {
  return (
    <View className="mb-3 flex-row items-center gap-2">
      <AppLogo />
      <Text className="text-[13px] font-bold tracking-tight text-white">MFS Next</Text>
      <View className="ml-auto rounded-full bg-white/15 px-2 py-0.5">
        <Text className="text-[10px] font-medium text-white/85">Demo · no real money</Text>
      </View>
    </View>
  );
}

/** The soft glow circle in the header corner. */
export function HeaderGlow() {
  return <View pointerEvents="none" className="absolute -right-10 -top-16 h-40 w-40 rounded-full bg-white/10" />;
}
