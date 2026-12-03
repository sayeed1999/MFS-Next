import type { ReactNode } from "react";
import type { ChatMessage } from "@/lib/api/types";
import { renderCard } from "../cards/registry";
import { BotAvatar } from "./BotAvatar";

export function UserBubble({ text }: { text: string }) {
  return (
    <div className="in-r mb-3 flex justify-end">
      <div className="max-w-[78%] whitespace-pre-line break-words rounded-2xl rounded-br-md bg-gradient-to-br from-bk-500 to-[#F0418C] px-3.5 py-2.5 text-[14px] text-white shadow-md shadow-bk-500/25">
        {text}
      </div>
    </div>
  );
}

function BotRow({ children, delay }: { children: ReactNode; delay?: number }) {
  return (
    <div className="in-l mb-3 flex items-end gap-2" style={delay ? { animationDelay: `${delay}s` } : undefined}>
      <BotAvatar />
      {children}
    </div>
  );
}

function TextBubble({ text }: { text: string }) {
  return (
    <div className="max-w-[78%] whitespace-pre-line break-words rounded-2xl rounded-bl-md bg-white px-3.5 py-2.5 text-[14px] shadow-sm ring-1 ring-black/5 dark:bg-[#1F1824] dark:ring-white/10">
      {text}
    </div>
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

export function ErrorBubble({ text }: { text: string }) {
  return (
    <BotRow>
      <div role="alert" className="max-w-[78%] rounded-2xl rounded-bl-md bg-rose-50 px-3.5 py-2.5 text-[14px] text-rose-700 ring-1 ring-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:ring-rose-500/30">
        {text}
      </div>
    </BotRow>
  );
}

export function TypingIndicator() {
  return (
    <div className="typing mb-3 flex items-end gap-2" role="status" aria-label="MFS Next is typing">
      <BotAvatar />
      <div className="flex gap-1 rounded-2xl rounded-bl-md bg-white px-4 py-3 shadow-sm ring-1 ring-black/5 dark:bg-[#1F1824] dark:ring-white/10">
        <span className="dot h-2 w-2 rounded-full bg-bk-500" />
        <span className="dot h-2 w-2 rounded-full bg-bk-500" />
        <span className="dot h-2 w-2 rounded-full bg-bk-500" />
      </div>
    </div>
  );
}

/** Stands in for the PIN in the chat (design 10); the digits are never shown. */
export function PinEnteredBubble() {
  return (
    <div className="in-r mb-3 flex justify-end">
      <div className="inline-flex items-center gap-2 rounded-2xl rounded-br-md bg-gradient-to-br from-bk-500 to-[#F0418C] px-3.5 py-2.5 text-[14px] text-white shadow-md shadow-bk-500/25">
        <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <rect x="4" y="10" width="16" height="11" rx="3" />
          <path d="M8 10V7a4 4 0 0 1 8 0v3" />
        </svg>
        PIN entered
      </div>
    </div>
  );
}
