import { type ReactNode, useEffect, useState } from "react";
import { Animated, Pressable, Text, View } from "react-native";
import type { ChatMessage } from "@/lib/api/types";
import { LockIcon } from "@/components/icons";
import { renderCard } from "../cards/registry";
import { Appear } from "./Appear";
import { BotAvatar } from "./BotAvatar";

export function UserBubble({ text }: { text: string }) {
  return (
    <Appear from="right" style={{ marginBottom: 12, flexDirection: "row", justifyContent: "flex-end" }}>
      <View className="max-w-[78%] rounded-2xl rounded-br-md bg-bk-500 px-3.5 py-2.5 shadow-md shadow-bk-500/25">
        <Text className="text-[14px] text-white">{text}</Text>
      </View>
    </Appear>
  );
}

/** The chat side of an authorised PIN (R-05): never the digits. */
export function PinEnteredBubble() {
  return (
    <Appear from="right" style={{ marginBottom: 12, flexDirection: "row", justifyContent: "flex-end" }}>
      <View className="flex-row items-center gap-2 rounded-2xl rounded-br-md bg-bk-500 px-3.5 py-2.5 shadow-md shadow-bk-500/25">
        <LockIcon size={16} />
        <Text className="text-[14px] text-white">PIN entered</Text>
      </View>
    </Appear>
  );
}

function BotRow({ children, delay }: { children: ReactNode; delay?: number }) {
  return (
    <Appear from="left" delay={delay} style={{ marginBottom: 12 }}>
      <View className="flex-row items-end gap-2">
        <BotAvatar />
        {children}
      </View>
    </Appear>
  );
}

function TextBubble({ text }: { text: string }) {
  return (
    <View className="max-w-[78%] shrink rounded-2xl rounded-bl-md border border-black/5 bg-white px-3.5 py-2.5 shadow-sm">
      <Text className="text-[14px] text-ink">{text}</Text>
    </View>
  );
}

interface BotProps {
  message: ChatMessage;
  /** Seconds to wait before it slides in, to stagger a reply. */
  delay: number;
  onSend: (text: string) => void;
  busy: boolean;
  customerNumber: string | null;
}

/** One assistant message: a registered card (which places the text itself), or a text bubble. */
export function BotMessage({ message, delay, onSend, busy, customerNumber }: BotProps) {
  const card = message.card ? renderCard({ card: message.card, text: message.text, onSend, busy, customerNumber }) : null;
  if (card) return <BotRow delay={delay}>{card}</BotRow>;
  // Unknown card types render nothing; the text still shows.
  if (!message.text) return null;
  return (
    <BotRow delay={delay}>
      <TextBubble text={message.text} />
    </BotRow>
  );
}

/** A message the app adds itself (not from the assistant), styled as a plain bot bubble. */
export function LocalBotBubble({ text }: { text: string }) {
  return (
    <BotRow>
      <TextBubble text={text} />
    </BotRow>
  );
}

export function ErrorBubble({ text }: { text: string }) {
  return (
    <BotRow>
      <View accessibilityRole="alert" className="max-w-[78%] shrink rounded-2xl rounded-bl-md border border-rose-200 bg-rose-50 px-3.5 py-2.5">
        <Text className="text-[14px] text-rose-700">{text}</Text>
      </View>
    </BotRow>
  );
}

/** NETWORK_ERROR (R-11): the request never got an answer; Try again re-sends the same text once. */
export function UnreachableBubble({ onRetry, disabled }: { onRetry: () => void; disabled: boolean }) {
  return (
    <BotRow>
      <View accessibilityRole="alert" className="max-w-[78%] shrink rounded-2xl rounded-bl-md border border-rose-200 bg-rose-50 px-3.5 py-3">
        <Text className="text-[14px] font-semibold text-rose-700">The demo is not reachable.</Text>
        <Text className="mt-0.5 text-xs leading-snug text-rose-700/80">Check that this phone is on the same Wi-Fi as the demo computer.</Text>
        <Pressable
          accessibilityRole="button"
          onPress={onRetry}
          disabled={disabled}
          className={`mt-2.5 self-start rounded-full bg-bk-500 px-4 py-2 active:bg-bk-600 ${disabled ? "opacity-60" : ""}`}
        >
          <Text className="text-sm font-semibold text-white">Try again</Text>
        </Pressable>
      </View>
    </BotRow>
  );
}

function Dot({ delay }: { delay: number }) {
  const [v] = useState(() => new Animated.Value(0.3));
  useEffect(() => {
    const loop = Animated.loop(
      Animated.sequence([
        Animated.delay(delay),
        Animated.timing(v, { toValue: 1, duration: 300, useNativeDriver: true }),
        Animated.timing(v, { toValue: 0.3, duration: 300, useNativeDriver: true }),
        Animated.delay(400 - delay),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [v, delay]);
  return <Animated.View style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: "#E2136E", opacity: v }} />;
}

export function TypingIndicator() {
  return (
    <View accessibilityRole="progressbar" accessibilityLabel="MFS Next is typing" className="mb-3 flex-row items-end gap-2">
      <BotAvatar />
      <View className="flex-row gap-1 rounded-2xl rounded-bl-md border border-black/5 bg-white px-4 py-3 shadow-sm">
        <Dot delay={0} />
        <Dot delay={150} />
        <Dot delay={300} />
      </View>
    </View>
  );
}
