import type { ReactNode } from "react";
import { Text, View } from "react-native";

const WIDTH = { md: "w-[80%]", lg: "w-[84%]" } as const;

/** The white bubble every card sits in (rounded, small bottom-left corner like a bot bubble). */
export function CardFrame({ width = "lg", children }: { width?: keyof typeof WIDTH; children: ReactNode }) {
  return (
    <View className={`${WIDTH[width]} overflow-hidden rounded-2xl rounded-bl-md border border-black/5 bg-white shadow-md shadow-bk-500/10`}>
      {children}
    </View>
  );
}

/** The card's message text. */
export function CardText({ text, className = "px-4 pb-2 pt-3" }: { text: string; className?: string }) {
  if (!text) return null;
  return <Text className={`${className} text-[14px] leading-snug text-ink`}>{text}</Text>;
}

/** Small grey footnote under a card body, e.g. the capped note. */
export function CardNote({ children }: { children: ReactNode }) {
  return (
    <View className="border-t border-black/5 px-4 py-2.5">
      <Text className="text-xs leading-snug text-slate-500">{children}</Text>
    </View>
  );
}
