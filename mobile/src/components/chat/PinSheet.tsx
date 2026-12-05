import { type ReactNode, useEffect, useRef, useState } from "react";
import { Animated, KeyboardAvoidingView, Modal, Platform, Pressable, Text, TextInput, type TextInputInstance, View } from "react-native";
import { LockIcon } from "@/components/icons";
import { triesText } from "../cards/PinRequestCard";

const PIN_LENGTH = 5;

/** Something to show under the dots: a request error, or "not reachable" with Try again (R-11). */
export type PinNotice = { kind: "error"; text: string } | { kind: "unreachable" } | null;

interface Props {
  /** Changes with every new `pin_request`: the body remounts (digits cleared, shake when wrong). */
  round: number;
  /** From the latest `pin_request` card; below 3 means the last PIN was wrong (design 09). */
  triesLeft: number;
  notice: PinNotice;
  busy: boolean;
  onAuthorise: (pin: string) => void;
  /** Re-posts the PIN whose reply was lost (only offered while `notice` is unreachable). */
  onRetry: () => void;
  onCancel: () => void;
}

/** Shakes its children once on mount when `on` (design 09 `shake`). */
function Shake({ on, children }: { on: boolean; children: ReactNode }) {
  const [x] = useState(() => new Animated.Value(0));
  useEffect(() => {
    if (!on) return;
    const step = (v: number) => Animated.timing(x, { toValue: v, duration: 60, useNativeDriver: true });
    const a = Animated.sequence([step(-8), step(8), step(-6), step(6), step(-3), step(0)]);
    a.start();
    return () => a.stop();
  }, [on, x]);
  return <Animated.View style={{ transform: [{ translateX: x }] }}>{children}</Animated.View>;
}

/**
 * Design screens 08 and 09 (mirrors web PinSheet). One hidden number-pad TextInput drawn as 5 dots.
 * The PIN lives only in this component's state until Authorise, then it is cleared; it is never
 * shown, logged, stored, or sent as a chat message. Remount (new `key`) after a wrong PIN.
 * Android back = Cancel.
 */
export function PinSheet({ round, ...props }: Props) {
  const { busy, onCancel } = props;
  return (
    <Modal transparent visible animationType="slide" statusBarTranslucent onRequestClose={busy ? () => {} : onCancel}>
      <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : "height"} style={{ flex: 1, justifyContent: "flex-end" }}>
        <View className="absolute inset-0 bg-scrim/55" />
        <PinBody key={round} {...props} />
      </KeyboardAvoidingView>
    </Modal>
  );
}

function PinBody({ triesLeft, notice, busy, onAuthorise, onRetry, onCancel }: Omit<Props, "round">) {
  const [pin, setPin] = useState("");
  const input = useRef<TextInputInstance>(null);
  const wrong = triesLeft < 3;
  const unreachable = notice?.kind === "unreachable";
  const full = pin.length === PIN_LENGTH;
  // While the reply is lost, the dots stay full: Try again re-posts the PIN already entered.
  const shown = unreachable ? PIN_LENGTH : pin.length;

  function authorise() {
    if (!full || busy) return;
    const p = pin;
    setPin(""); // cleared after every submit
    onAuthorise(p);
  }

  function cancel() {
    if (busy) return;
    setPin("");
    onCancel();
  }

  return (
    <View
      accessibilityViewIsModal
      accessibilityLabel="Enter your PIN"
      className="rounded-t-[32px] bg-white px-6 pb-7 pt-3 shadow-2xl"
    >
      <View className="mx-auto mb-5 h-1.5 w-10 rounded-full bg-slate-200" />
      <View className="items-center">
        <View className={`h-14 w-14 items-center justify-center rounded-2xl shadow-lg ${wrong ? "bg-red-500" : "bg-bk-500"}`}>
          <LockIcon size={28} keyhole={!wrong} />
        </View>
        <Text accessibilityRole="header" className="mt-3 text-lg font-bold text-ink">
          Enter your PIN
        </Text>
        {!wrong ? (
          <Text className="mt-1 text-center text-[13px] text-slate-500">
            To authorise this transaction. Your PIN stays hidden and is never shown in the chat.
          </Text>
        ) : null}
      </View>

      <View className={wrong ? "mt-4" : "mt-5"}>
        <Shake on={wrong}>
          <Text importantForAccessibility="no" className="mb-1.5 text-center text-xs font-semibold uppercase tracking-wider text-slate-500">
            5-digit PIN
          </Text>
          <Pressable
            accessibilityLabel={`5-digit PIN: ${shown} of ${PIN_LENGTH} digits entered`}
            onPress={() => input.current?.focus()}
            className={`mx-auto w-56 flex-row justify-center gap-3 rounded-2xl border-2 py-4 ${
              wrong && shown === 0 ? "border-red-500 bg-red-50" : "border-bk-400 bg-slate-50"
            }`}
          >
            {Array.from({ length: PIN_LENGTH }, (_, i) => (
              <View key={i} className={`h-3.5 w-3.5 rounded-full ${i < shown ? "bg-bk-500" : "bg-slate-300"}`} />
            ))}
            {/* The real input: invisible, on top of the dots, so a tap opens the number pad. */}
            <TextInput
              ref={input}
              value={pin}
              onChangeText={(t) => setPin(t.replace(/\D/g, "").slice(0, PIN_LENGTH))}
              keyboardType="number-pad"
              secureTextEntry
              maxLength={PIN_LENGTH}
              autoComplete="off"
              autoCorrect={false}
              importantForAutofill="no"
              contextMenuHidden
              caretHidden
              autoFocus
              editable={!busy && !unreachable}
              onSubmitEditing={authorise}
              accessibilityLabel="PIN"
              style={{ position: "absolute", top: 0, left: 0, right: 0, bottom: 0, opacity: 0, color: "transparent" }}
            />
          </Pressable>
        </Shake>
        {!wrong ? <Text className="mt-2 text-center text-[11px] text-slate-400">Demo PIN: 12345 · 3 tries allowed</Text> : null}
      </View>

      {wrong ? (
        <View accessibilityRole="alert" className="mx-auto mt-3 max-w-[300px] flex-row items-start gap-2 rounded-2xl border border-red-200 bg-red-50 px-3 py-2.5">
          <View className="mt-px h-4 w-4 items-center justify-center rounded-full border-2 border-red-700">
            <Text className="text-[9px] font-black leading-none text-red-700">!</Text>
          </View>
          <Text className="min-w-0 flex-1 text-[13px] text-red-700">
            <Text className="font-bold">That PIN is wrong.</Text> You have {triesText(triesLeft)}. After 3 wrong tries the transaction is cancelled and nothing moves.
          </Text>
        </View>
      ) : null}
      {unreachable ? (
        <View accessibilityRole="alert" className="mx-auto mt-3 max-w-[300px] items-center">
          <Text className="text-center text-[13px] font-semibold text-red-700">The demo is not reachable.</Text>
          <Text className="mt-0.5 text-center text-xs text-red-700/80">Check that this phone is on the same Wi-Fi as the demo computer.</Text>
        </View>
      ) : notice ? (
        <Text accessibilityRole="alert" className="mx-auto mt-3 max-w-[300px] text-center text-[13px] text-red-700">
          {notice.text}
        </Text>
      ) : null}

      <View className="mt-5 flex-row gap-3">
        <Pressable
          accessibilityRole="button"
          disabled={busy}
          onPress={cancel}
          className={`flex-1 items-center rounded-2xl bg-slate-100 py-3.5 active:bg-slate-200 ${busy ? "opacity-60" : ""}`}
        >
          <Text className="text-sm font-semibold text-slate-600">Cancel</Text>
        </Pressable>
        {unreachable ? (
          <Pressable
            accessibilityRole="button"
            disabled={busy}
            onPress={onRetry}
            className={`flex-[2] items-center rounded-2xl bg-bk-500 py-3.5 shadow-lg active:bg-bk-600 ${busy ? "opacity-50" : ""}`}
          >
            <Text className="text-sm font-semibold text-white">{busy ? "Checking..." : "Try again"}</Text>
          </Pressable>
        ) : (
          <Pressable
            accessibilityRole="button"
            accessibilityState={{ disabled: !full || busy }}
            disabled={!full || busy}
            onPress={authorise}
            className={`flex-[2] items-center rounded-2xl bg-bk-500 py-3.5 shadow-lg active:bg-bk-600 ${!full || busy ? "opacity-50" : ""}`}
          >
            <Text className="text-sm font-semibold text-white">{busy ? "Checking..." : "Authorise"}</Text>
          </Pressable>
        )}
      </View>
    </View>
  );
}
