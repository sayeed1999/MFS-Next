import { router } from "expo-router";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { FlatList, KeyboardAvoidingView, Pressable, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { Header } from "@/components/Header";
import { Unreachable } from "@/components/Unreachable";
import { ApiError, createConversation, getCustomer, sendMessage, sendPin } from "@/lib/api/client";
import type { ChatMessage, ChatReply, ChatState, Progress } from "@/lib/api/types";
import { errorText } from "@/lib/errors";
import { logger } from "@/lib/logger";
import { clearConversationId, getConversationId, getCustomerId, setConversationId, subscribeSession } from "@/lib/session";
import { useCurrentCustomer } from "@/lib/use-current-customer";
import { AgentChip, matchAgent, useAgents } from "./AgentChips";
import { processingSeconds } from "../cards/processing";
import { BotMessage, ErrorBubble, LocalBotBubble, PinEnteredBubble, TypingIndicator, UnreachableBubble, UserBubble } from "./Bubbles";
import { Composer } from "./Composer";
import { composerMode } from "./composer-mode";
import { type PinNotice, PinSheet } from "./PinSheet";
import { ProgressStepper } from "./ProgressStepper";
import { ReceiptChips, SWITCH_CHIP } from "./ReceiptChips";
import { SuggestionChips } from "./SuggestionChips";
import { useKeyboardOpen } from "./use-keyboard-open";
import { Welcome } from "./Welcome";

/**
 * One row of the message list. Cards are not listed here: a `bot` entry renders its card through
 * `cards/registry.ts`, so later tasks add card types without touching this list.
 */
type Entry =
  | { key: string; role: "user"; text: string }
  /** An authorised PIN: the chat shows "PIN entered", never the digits (R-05). */
  | { key: string; role: "pin" }
  /** A message the app adds itself, e.g. after a lost PIN reply (R-11). */
  | { key: string; role: "local"; text: string }
  | { key: string; role: "bot"; message: ChatMessage; delay: number }
  /** The step pill above the reply it belongs to (design screens 05 to 07). */
  | { key: string; role: "progress"; progress: Progress; delay: number }
  | { key: string; role: "error"; text: string }
  /** NETWORK_ERROR: `text` is re-sent by Try again. */
  | { key: string; role: "unreachable"; text: string };

const isNetwork = (e: unknown) => e instanceof ApiError && e.code === "NETWORK_ERROR";

/** Local message when a re-sent PIN finds nothing waiting: the lost reply had already gone through. */
const ALREADY_HANDLED = "This payment was already handled. Ask for your history to check it.";

/** Chat (designs 02, 03, 04, 19; mirrors web ChatScreen). Header, inverted message list, chips, composer. */
export function ChatScreen() {
  const insets = useSafeAreaInsets();
  const keyboardOpen = useKeyboardOpen();
  const { customer, error: customerError, reload } = useCurrentCustomer();
  const conversationId = useSyncExternalStore(subscribeSession, getConversationId, getConversationId);
  const [entries, setEntries] = useState<Entry[]>([]);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [chipDelay, setChipDelay] = useState(0);
  const [chatState, setChatState] = useState<ChatState>("idle");
  const [progress, setProgress] = useState<Progress | null>(null);
  const [inputMode, setInputMode] = useState<ChatReply["input_mode"]>("text");
  const [triesLeft, setTriesLeft] = useState(3);
  const [pinNotice, setPinNotice] = useState<PinNotice>(null);
  const [pinRound, setPinRound] = useState(0);
  const [receiptChips, setReceiptChips] = useState(false);
  const [balance, setBalance] = useState<number | null>(null);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);
  const busyRef = useRef(false);
  const seq = useRef(0);
  const balanceTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  /**
   * The PIN whose reply was lost (NETWORK_ERROR), kept in memory only so Try again can re-post it.
   * Cleared as soon as that request is sent again, or the sheet closes. Never logged or stored.
   */
  const lostPin = useRef<string | null>(null);

  // Opened /chat without a conversation (e.g. after a reload): start one for the stored customer.
  useEffect(() => {
    const customerId = getCustomerId();
    if (!customerId || getConversationId()) return;
    createConversation(customerId)
      .then((reply) => {
        setBalance(reply.balance_poisha);
        setConversationId(reply.conversation_id);
      })
      .catch((e: unknown) => setStartError(errorText(e)));
  }, []);

  useEffect(
    () => () => {
      if (balanceTimer.current) clearTimeout(balanceTimer.current);
      lostPin.current = null;
    },
    [],
  );

  /** Shows `poisha` in the header now (and drops a pending delayed update). */
  function showBalance(poisha: number) {
    if (balanceTimer.current) clearTimeout(balanceTimer.current);
    balanceTimer.current = null;
    setBalance(poisha);
  }

  function apply(reply: ChatReply) {
    const batch = ++seq.current;
    const added: Entry[] = [];
    // The step pill sits above the reply it belongs to (design screens 05 to 07).
    if (reply.progress) added.push({ key: `p${batch}`, role: "progress", progress: reply.progress, delay: 0 });
    let delay = reply.progress ? 0.1 : 0;
    let pinCard: number | null = null;
    let receipt = false;
    reply.messages.forEach((m, i) => {
      added.push({ key: `b${batch}-${m.id}-${i}`, role: "bot", message: m, delay });
      delay += 0.15;
      // What follows the processing steps (the receipt) waits until every step has shown (design 10).
      if (m.card?.type === "processing") delay += processingSeconds(m.card.steps.length);
      if (m.card?.type === "pin_request") pinCard = m.card.tries_left;
      if (m.card?.type === "receipt") receipt = true;
    });
    setEntries((prev) => [...prev, ...added]);
    setSuggestions(reply.suggestions);
    setChipDelay(delay);
    setChatState(reply.state);
    setProgress(reply.progress);
    setInputMode(reply.input_mode);
    setReceiptChips(receipt);
    if (pinCard !== null) {
      setTriesLeft(pinCard);
      setPinRound(batch); // fresh PIN sheet: digits cleared, shakes when wrong
    }
    setPinNotice(null);
    if (reply.input_mode !== "pin") lostPin.current = null;
    // Every reply carries the balance; the header moves old -> new when the receipt shows, not before.
    if (delay > 0.5) {
      if (balanceTimer.current) clearTimeout(balanceTimer.current);
      balanceTimer.current = setTimeout(() => setBalance(reply.balance_poisha), delay * 1000);
    } else {
      showBalance(reply.balance_poisha);
    }
  }

  /** Returns true when the error was handled by leaving the chat. */
  function leaveIfGone(e: unknown): boolean {
    if (e instanceof ApiError && e.code === "CONVERSATION_NOT_FOUND") {
      // Conversation gone (demo reset or assistant restart): pick a customer again.
      logger.info("conversation not found, back to picker");
      clearConversationId();
      router.replace("/");
      return true;
    }
    return false;
  }

  /** Sends `raw`. `retry` re-sends a text whose request never got an answer, without a second bubble. */
  async function send(raw: string, retry = false) {
    const text = raw.trim();
    if (!text || busyRef.current || !conversationId) return;
    busyRef.current = true;
    setBusy(true);
    setEntries((prev) => {
      // An older "not reachable" row can no longer re-send once the chat moves on.
      const settled = prev.map((e): Entry => (e.role === "unreachable" ? { key: e.key, role: "error", text: "The demo is not reachable." } : e));
      return retry ? settled : [...settled, { key: `u${++seq.current}`, role: "user", text }];
    });
    setSuggestions([]);
    setReceiptChips(false);
    try {
      apply(await sendMessage(conversationId, text));
      // A re-sent text that is still in the box has now gone through.
      if (retry) setDraft((d) => (d.trim() === text ? "" : d));
    } catch (e) {
      if (leaveIfGone(e)) return;
      // The PIN sheet covers the chat: say it there too (e.g. Cancel did not get through).
      if (inputMode === "pin") setPinNotice({ kind: "error", text: errorText(e) });
      setEntries((prev) => [
        ...prev,
        isNetwork(e) ? { key: `n${++seq.current}`, role: "unreachable", text } : { key: `e${++seq.current}`, role: "error", text: errorText(e) },
      ]);
      // The failed text stays in the composer (unless something new was typed meanwhile).
      setDraft((d) => (d.trim() ? d : text));
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }

  /**
   * Posts the PIN to POST /pin only (R-05). `again` re-posts the PIN whose reply was lost, once per
   * tap; the chat then shows no second "PIN entered".
   */
  async function postPin(pin: string, again: boolean) {
    if (busyRef.current || !conversationId) return;
    busyRef.current = true;
    setBusy(true);
    lostPin.current = null;
    if (!again) setEntries((prev) => [...prev, { key: `k${++seq.current}`, role: "pin" }]);
    setPinNotice(null);
    try {
      apply(await sendPin(conversationId, pin));
    } catch (e) {
      if (leaveIfGone(e)) return;
      if (isNetwork(e)) {
        // The reply may be lost after the payment went through; Try again is safe (409 below).
        lostPin.current = pin;
        setPinNotice({ kind: "unreachable" });
      } else if (e instanceof ApiError && e.code === "NO_PENDING_PIN") {
        // Nothing waits for a PIN any more. After a lost reply this means the payment was handled.
        setInputMode("text");
        setEntries((prev) => [
          ...prev,
          again ? { key: `l${++seq.current}`, role: "local", text: ALREADY_HANDLED } : { key: `e${++seq.current}`, role: "error", text: "There is no payment waiting for a PIN." },
        ]);
        await refreshBalance();
      } else {
        setPinNotice({ kind: "error", text: errorText(e) });
      }
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }

  /** GET /v1/customers/{id}: the header shows the balance the server has now. */
  async function refreshBalance() {
    const customerId = getCustomerId();
    if (!customerId) return;
    try {
      showBalance((await getCustomer(customerId)).balance_poisha);
    } catch (e) {
      logger.warn("balance refresh failed", { code: e instanceof ApiError ? e.code : "unknown" });
    }
  }

  function retryPin() {
    const pin = lostPin.current;
    if (pin) void postPin(pin, true);
  }

  function cancelPin() {
    lostPin.current = null;
    void send("Cancel");
  }

  function onReceiptChip(text: string) {
    if (text === SWITCH_CHIP) {
      router.replace("/");
      return;
    }
    void send(text);
  }

  function retry(entry: Extract<Entry, { role: "unreachable" }>) {
    setEntries((prev) => prev.filter((e) => e.key !== entry.key));
    void send(entry.text, true);
  }

  function sendTyped(text: string) {
    setDraft("");
    void send(text);
  }

  const ready = Boolean(conversationId && customer);

  // Cash out agent step (design 12): agent suggestions become rows with the agent's number; Cancel stays a pill.
  const agentStep = progress?.steps.find((s) => !s.done)?.key === "agent_number";
  const agents = useAgents(agentStep);
  const renderChip = agentStep
    ? (text: string) => (/^(cancel|no|stop)$/i.test(text.trim()) ? null : <AgentChip text={text} agent={matchAgent(agents, text)} disabled={!ready} onSend={send} />)
    : undefined;
  const welcome = entries.length === 0;
  const loadError = customerError ? errorText(customerError) : startError;

  function renderEntry(e: Entry) {
    switch (e.role) {
      case "user":
        return <UserBubble text={e.text} />;
      case "pin":
        return <PinEnteredBubble />;
      case "local":
        return <LocalBotBubble text={e.text} />;
      case "progress":
        return <ProgressStepper progress={e.progress} delay={e.delay} />;
      case "bot":
        return <BotMessage message={e.message} delay={e.delay} onSend={send} busy={busy} customerNumber={customer?.number ?? null} />;
      case "unreachable":
        return <UnreachableBubble disabled={busy} onRetry={() => retry(e)} />;
      default:
        return <ErrorBubble text={e.text} />;
    }
  }

  let body;
  if (welcome && customer && !startError) {
    body = <Welcome name={customer.name} disabled={!ready || busy} onSend={send} />;
  } else if (welcome && isNetwork(customerError)) {
    body = (
      <View className="flex-1 justify-center px-4">
        <Unreachable onRetry={reload} />
      </View>
    );
  } else if (welcome && loadError) {
    body = (
      <View accessibilityRole="alert" className="flex-1 items-center justify-center px-8">
        <Text className="text-center text-sm text-rose-700">{loadError}</Text>
        {customerError ? (
          <Pressable accessibilityRole="button" onPress={reload} className="mt-4 rounded-full bg-bk-500 px-5 py-2 active:bg-bk-600">
            <Text className="text-sm font-semibold text-white">Try again</Text>
          </Pressable>
        ) : null}
      </View>
    );
  } else if (welcome) {
    body = (
      <View className="flex-1 items-center justify-center">
        <Text className="text-sm text-slate-500">Loading your chat...</Text>
      </View>
    );
  } else {
    // Inverted: the newest message sits at the bottom, just above the composer, and stays there when the keyboard opens.
    body = (
      <FlatList
        inverted
        data={[...entries].reverse()}
        keyExtractor={(e) => e.key}
        renderItem={({ item }) => renderEntry(item)}
        ListHeaderComponent={busy ? <TypingIndicator /> : undefined}
        ListFooterComponent={
          <View className="mb-4 items-center">
            <View className="rounded-full bg-black/5 px-3 py-1">
              <Text className="text-[11px] text-slate-500">Today</Text>
            </View>
          </View>
        }
        contentContainerStyle={{ paddingHorizontal: 16, paddingVertical: 16 }}
        keyboardShouldPersistTaps="handled"
        keyboardDismissMode="on-drag"
        alwaysBounceHorizontal={false}
        showsHorizontalScrollIndicator={false}
        accessibilityLiveRegion="polite"
      />
    );
  }

  return (
    <View className="flex-1 bg-surface">
      <Header customer={customer} balancePoisha={balance} error={loadError} />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        {body}
        {busy ? null : receiptChips ? (
          <ReceiptChips
            suggestions={suggestions}
            disabled={!ready}
            baseDelay={chipDelay}
            onChip={onReceiptChip}
            onDone={() => {
              setReceiptChips(false);
              setSuggestions([]);
            }}
          />
        ) : (
          <SuggestionChips suggestions={suggestions} disabled={!ready} onSend={send} baseDelay={chipDelay} renderChip={renderChip} />
        )}
        <Composer
          variant={welcome ? "welcome" : "chat"}
          mode={welcome ? undefined : composerMode(chatState, progress)}
          value={draft}
          onChangeText={setDraft}
          busy={busy}
          disabled={!ready}
          onSend={sendTyped}
          bottomInset={keyboardOpen ? 0 : insets.bottom}
        />
      </KeyboardAvoidingView>
      {inputMode === "pin" ? (
        <PinSheet
          round={pinRound}
          triesLeft={triesLeft}
          notice={pinNotice}
          busy={busy}
          onAuthorise={(pin) => void postPin(pin, false)}
          onRetry={retryPin}
          onCancel={cancelPin}
        />
      ) : null}
    </View>
  );
}
