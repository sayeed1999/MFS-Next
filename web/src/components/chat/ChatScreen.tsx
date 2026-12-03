"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { ApiError, createConversation, sendMessage, sendPin } from "@/lib/api/client";
import type { ChatMessage, ChatReply, ChatState, Progress } from "@/lib/api/types";
import { errorText } from "@/lib/errors";
import { logger } from "@/lib/logger";
import { clearConversationId, getConversationId, getCustomerId, setConversationId, subscribeSession } from "@/lib/session";
import { useCurrentCustomer } from "@/lib/use-current-customer";
import { processingSeconds } from "../cards/processing";
import { Header } from "../Header";
import { AgentChip, matchAgent, useAgents } from "./AgentChips";
import { BotMessage, ErrorBubble, PinEnteredBubble, TypingIndicator, UserBubble } from "./Bubbles";
import { Composer } from "./Composer";
import { composerMode } from "./composer-mode";
import { PinSheet } from "./PinSheet";
import { ProgressStepper } from "./ProgressStepper";
import { ReceiptChips, SWITCH_CHIP } from "./ReceiptChips";
import { SuggestionChips } from "./SuggestionChips";
import { Welcome } from "./Welcome";

type Entry =
  | { key: string; role: "user"; text: string }
  | { key: string; role: "pin" }
  | { key: string; role: "bot"; message: ChatMessage; delay: number }
  | { key: string; role: "progress"; progress: Progress; delay: number }
  | { key: string; role: "error"; text: string };

export function ChatScreen() {
  const router = useRouter();
  const { customer, error: customerError } = useCurrentCustomer();
  const conversationId = useSyncExternalStore(subscribeSession, getConversationId, () => null);
  const [entries, setEntries] = useState<Entry[]>([]);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [chipDelay, setChipDelay] = useState(0);
  const [chatState, setChatState] = useState<ChatState>("idle");
  const [progress, setProgress] = useState<Progress | null>(null);
  const [inputMode, setInputMode] = useState<ChatReply["input_mode"]>("text");
  const [triesLeft, setTriesLeft] = useState(3);
  const [pinError, setPinError] = useState<string | null>(null);
  const [pinRound, setPinRound] = useState(0);
  const [receiptChips, setReceiptChips] = useState(false);
  const [balance, setBalance] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);
  const seq = useRef(0);
  const listEnd = useRef<HTMLDivElement>(null);
  const balanceTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Opened /chat without a conversation (e.g. a fresh tab): start one for the stored customer.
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

  // Keep the newest message in view.
  useEffect(() => {
    listEnd.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [entries, busy]);

  useEffect(
    () => () => {
      if (balanceTimer.current) clearTimeout(balanceTimer.current);
    },
    [],
  );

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
    setPinError(null);
    // The header balance moves old -> new when the receipt shows, not before.
    if (balanceTimer.current) clearTimeout(balanceTimer.current);
    if (delay > 0.5) balanceTimer.current = setTimeout(() => setBalance(reply.balance_poisha), delay * 1000);
    else setBalance(reply.balance_poisha);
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

  async function send(raw: string) {
    const text = raw.trim();
    if (!text || busy || !conversationId) return;
    setEntries((prev) => [...prev, { key: `u${++seq.current}`, role: "user", text }]);
    setSuggestions([]);
    setReceiptChips(false);
    setBusy(true);
    try {
      apply(await sendMessage(conversationId, text));
    } catch (e) {
      if (leaveIfGone(e)) return;
      if (inputMode === "pin") setPinError(errorText(e));
      setEntries((prev) => [...prev, { key: `e${++seq.current}`, role: "error", text: errorText(e) }]);
    } finally {
      setBusy(false);
    }
  }

  // The PIN goes only to POST /pin; the chat shows "PIN entered", never the digits (R-05).
  async function authorise(pin: string) {
    if (busy || !conversationId) return;
    setEntries((prev) => [...prev, { key: `k${++seq.current}`, role: "pin" }]);
    setPinError(null);
    setBusy(true);
    try {
      apply(await sendPin(conversationId, pin));
    } catch (e) {
      if (leaveIfGone(e)) return;
      if (e instanceof ApiError && e.code === "NO_PENDING_PIN") {
        // Nothing is waiting for a PIN any more: close the sheet and say so in the chat.
        setInputMode("text");
        setEntries((prev) => [...prev, { key: `e${++seq.current}`, role: "error", text: "There is no payment waiting for a PIN." }]);
        return;
      }
      setPinError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  function onChip(text: string) {
    if (receiptChips && text === SWITCH_CHIP) {
      router.push("/");
      return;
    }
    void send(text);
  }

  const ready = Boolean(conversationId && customer);
  const error = customerError ?? startError;

  // Cash out agent step (design 12): agent suggestions become rows with the agent's number.
  const agentStep = progress?.steps.find((s) => !s.done)?.key === "agent_number";
  const agents = useAgents(agentStep);
  const renderChip = agentStep
    ? (text: string, i: number) =>
        /^(cancel|no|stop)$/i.test(text.trim()) ? null : (
          <AgentChip text={text} agent={matchAgent(agents, text)} index={i} disabled={!ready} baseDelay={chipDelay} onSend={send} />
        )
    : undefined;

  return (
    <>
      <Header customer={customer} balancePoisha={balance} error={error} />

      {entries.length === 0 && customer && !startError ? (
        <Welcome name={customer.name} disabled={!ready || busy} onSend={send} />
      ) : (
        <main className="flex flex-1 flex-col overflow-y-auto px-4 py-4" aria-live="polite">
          <div className="mt-auto">
            {entries.length > 0 && (
              <div className="mb-4 flex justify-center">
                <span className="rounded-full bg-black/5 px-3 py-1 text-[11px] text-slate-500 dark:bg-white/10 dark:text-slate-400">Today</span>
              </div>
            )}
            {!customer && !error && <p className="py-10 text-center text-sm text-slate-500 dark:text-slate-400">Loading your chat...</p>}
            {error && entries.length === 0 && (
              <p role="alert" className="py-10 text-center text-sm text-rose-700 dark:text-rose-300">
                {error}
              </p>
            )}
            {entries.map((e) =>
              e.role === "user" ? (
                <UserBubble key={e.key} text={e.text} />
              ) : e.role === "pin" ? (
                <PinEnteredBubble key={e.key} />
              ) : e.role === "progress" ? (
                <ProgressStepper key={e.key} progress={e.progress} delay={e.delay} />
              ) : e.role === "bot" ? (
                <BotMessage key={e.key} message={e.message} delay={e.delay} onSend={send} busy={busy} customerNumber={customer?.number ?? null} />
              ) : (
                <ErrorBubble key={e.key} text={e.text} />
              ),
            )}
            {busy && <TypingIndicator />}
            <div ref={listEnd} />
          </div>
        </main>
      )}

      {!busy &&
        (receiptChips ? (
          <ReceiptChips suggestions={suggestions} disabled={!ready} baseDelay={chipDelay} onChip={onChip} onDone={() => {
              setReceiptChips(false);
              setSuggestions([]);
            }} />
        ) : (
          <SuggestionChips suggestions={suggestions} disabled={!ready} onSend={send} baseDelay={chipDelay} renderChip={renderChip} />
        ))}
      <Composer
        variant={entries.length === 0 ? "welcome" : "chat"}
        mode={entries.length === 0 ? undefined : composerMode(chatState, progress)}
        busy={busy}
        disabled={!ready}
        onSend={send}
      />

      {inputMode === "pin" && (
        <PinSheet key={pinRound} triesLeft={triesLeft} error={pinError} busy={busy} onAuthorise={authorise} onCancel={() => void send("Cancel")} />
      )}
    </>
  );
}
