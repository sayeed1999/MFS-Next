import { Text, View } from "react-native";

const SIZES = {
  sm: { box: "h-6 w-6 rounded-[7px]", n: "text-[15px]", arrow: "text-[13px]" },
  lg: { box: "h-9 w-9 rounded-[10px]", n: "text-[22px]", arrow: "text-[19px]" },
} as const;

/** The MFS Next mark (design/app/*.html SVG): white tile, pink N, violet arrow. Built from Views, no SVG library. */
export function AppLogo({ size = "sm" }: { size?: keyof typeof SIZES }) {
  const s = SIZES[size];
  return (
    <View
      accessibilityRole="image"
      accessibilityLabel="MFS Next logo"
      className={`${s.box} shrink-0 flex-row items-center justify-center bg-white shadow`}
    >
      <Text className={`${s.n} font-black leading-none text-bk-500`}>N</Text>
      <Text className={`${s.arrow} -ml-px font-black leading-none text-accent`}>›</Text>
    </View>
  );
}
