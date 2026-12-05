// Copied from web/src/components/settings/actions.tsx (ACTIONS data; icons drawn with native views); contracts/api.md is the source of truth.
import type { ReactNode } from "react";
import { Text, View } from "react-native";
import type { Action } from "@/lib/api/types";

export interface ActionInfo {
  key: Action;
  label: string;
  example: string;
  tile: string;
  icon: ReactNode;
}

const glyph = (char: string, color: string) => (
  <Text accessibilityElementsHidden importantForAccessibility="no" className={`text-base font-bold leading-none ${color}`}>
    {char}
  </Text>
);

/** Phone outline for "Mobile recharge". */
const phone = (
  <View accessibilityElementsHidden importantForAccessibility="no" className="h-[18px] w-[11px] items-center justify-end rounded-[3px] border-2 border-violet-600 pb-[2px]">
    <View className="h-[2px] w-[4px] rounded-full bg-violet-600" />
  </View>
);

// Order and look from design screen 16 (mirrors web/src/components/settings/actions.tsx).
export const ACTIONS: ActionInfo[] = [
  {
    key: "send_money",
    label: "Send money",
    example: "send 50tk to Tania",
    tile: "bg-fuchsia-100",
    icon: glyph("➤", "text-fuchsia-600"),
  },
  {
    key: "cash_out",
    label: "Cash out",
    example: "cash out 500 at Mirpur Telecom",
    tile: "bg-bk-50",
    icon: glyph("⌂", "text-bk-600"),
  },
  {
    key: "mobile_recharge",
    label: "Mobile recharge",
    example: "recharge 50 to my number",
    tile: "bg-violet-100",
    icon: phone,
  },
];
