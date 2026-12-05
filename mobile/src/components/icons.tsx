import { Text, View } from "react-native";

/** Settings "sliders" icon (Header.tsx SVG), drawn with Views. */
export function SlidersIcon() {
  const rows = [
    { left: 9, right: 3 },
    { left: 3, right: 9 },
    { left: 11, right: 1 },
  ];
  return (
    <View className="h-5 w-5 justify-between py-0.5" accessibilityElementsHidden importantForAccessibility="no">
      {rows.map((r, i) => (
        <View key={i} className="flex-row items-center">
          <View className="h-[2px] rounded-full bg-white" style={{ width: r.left }} />
          <View className="mx-px h-[6px] w-[6px] rounded-full border-2 border-white" />
          <View className="h-[2px] rounded-full bg-white" style={{ width: r.right }} />
        </View>
      ))}
    </View>
  );
}

/** Left chevron for back buttons. */
export function BackIcon() {
  return (
    <View className="h-5 w-5 items-center justify-center" accessibilityElementsHidden importantForAccessibility="no">
      <View className="ml-1 h-2.5 w-2.5 -rotate-45 border-l-[2.4px] border-t-[2.4px] border-white" />
    </View>
  );
}

/** Circular "reset" arrow (CustomerPicker.tsx SVG), as a text glyph. */
export function ResetIcon({ large = false, color = "#C70F60" }: { large?: boolean; color?: string }) {
  return (
    <Text
      accessibilityElementsHidden
      importantForAccessibility="no"
      style={{ color }}
      className={`${large ? "text-[28px]" : "text-base"} font-bold leading-none`}
    >
      ↻
    </Text>
  );
}

/** Lightning bolt (settings banner and consent sheet). */
export function ZapIcon({ large = false }: { large?: boolean }) {
  return (
    <Text
      accessibilityElementsHidden
      importantForAccessibility="no"
      className={`${large ? "text-[30px]" : "text-[22px]"} font-black leading-none text-white`}
    >
      ϟ
    </Text>
  );
}

/** A single-character glyph used as an icon, hidden from screen readers. */
export function Glyph({ char, className }: { char: string; className: string }) {
  return (
    <Text accessibilityElementsHidden importantForAccessibility="no" className={`font-bold leading-none ${className}`}>
      {char}
    </Text>
  );
}

/** Wallet outline ("balance"), drawn with Views. */
export function WalletIcon({ color = "#FFFFFF" }: { color?: string }) {
  return (
    <View
      accessibilityElementsHidden
      importantForAccessibility="no"
      className="h-[14px] w-[18px] justify-start rounded-[3px] border-2 pt-[2px]"
      style={{ borderColor: color }}
    >
      <View className="h-[2px] w-full" style={{ backgroundColor: color }} />
      <View className="absolute bottom-[2px] right-[2px] h-[2px] w-[4px] rounded-full" style={{ backgroundColor: color }} />
    </View>
  );
}

/** Phone outline ("recharge"), drawn with Views. */
export function PhoneIcon({ color = "#FFFFFF" }: { color?: string }) {
  return (
    <View
      accessibilityElementsHidden
      importantForAccessibility="no"
      className="h-[18px] w-[11px] items-center justify-end rounded-[3px] border-2 pb-[2px]"
      style={{ borderColor: color }}
    >
      <View className="h-[2px] w-[4px] rounded-full" style={{ backgroundColor: color }} />
    </View>
  );
}

/** Person outline (head and shoulders), drawn with Views. */
export function PersonIcon({ color = "#FFFFFF", size = 20 }: { color?: string; size?: number }) {
  const head = Math.round(size * 0.4);
  const body = Math.round(size * 0.75);
  const stroke = size >= 18 ? 2 : 1.5;
  return (
    <View accessibilityElementsHidden importantForAccessibility="no" style={{ width: size, height: size, alignItems: "center" }}>
      <View style={{ width: head, height: head, borderRadius: head / 2, borderWidth: stroke, borderColor: color, marginTop: 1 }} />
      <View
        style={{
          width: body,
          height: Math.round(size * 0.4),
          marginTop: 1,
          borderTopLeftRadius: body / 2,
          borderTopRightRadius: body / 2,
          borderWidth: stroke,
          borderBottomWidth: 0,
          borderColor: color,
        }}
      />
    </View>
  );
}

/** Right chevron, e.g. at the end of a tappable row. */
export function ChevronRightIcon({ color = "#E2136E" }: { color?: string }) {
  return (
    <View className="h-4 w-4 items-center justify-center" accessibilityElementsHidden importantForAccessibility="no">
      <View className="mr-1 h-2 w-2 rotate-45 border-r-[2.4px] border-t-[2.4px]" style={{ borderColor: color }} />
    </View>
  );
}

/** Padlock (PIN), drawn with Views: a shackle over a rounded body. */
export function LockIcon({ color = "#FFFFFF", size = 24, keyhole = false }: { color?: string; size?: number; keyhole?: boolean }) {
  const stroke = size >= 20 ? 2.2 : 1.6;
  const bodyW = Math.round(size * 0.68);
  const bodyH = Math.round(size * 0.5);
  const shackleW = Math.round(size * 0.4);
  return (
    <View accessibilityElementsHidden importantForAccessibility="no" style={{ width: size, height: size, alignItems: "center", justifyContent: "flex-end" }}>
      <View
        style={{
          width: shackleW,
          height: Math.round(size * 0.42),
          marginBottom: -stroke,
          borderTopLeftRadius: shackleW / 2,
          borderTopRightRadius: shackleW / 2,
          borderWidth: stroke,
          borderBottomWidth: 0,
          borderColor: color,
        }}
      />
      <View
        style={{ width: bodyW, height: bodyH, borderRadius: Math.max(2, size * 0.12), borderWidth: stroke, borderColor: color, alignItems: "center", justifyContent: "center" }}
      >
        {keyhole ? <View style={{ width: stroke * 1.6, height: stroke * 1.6, borderRadius: stroke, backgroundColor: color }} /> : null}
      </View>
    </View>
  );
}
