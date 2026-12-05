import type { ComponentType } from "react";
import type { Card } from "@/lib/api/types";

/** Props every card gets (mirrors web/src/components/cards/types.ts). */
export interface CardProps<T extends Card = Card> {
  card: T;
  /** The message text that came with the card; each card decides where it goes. */
  text: string;
  /** Send a chat message, e.g. when an example inside the card is tapped. */
  onSend: (text: string) => void;
  /** True while a request is open. */
  busy: boolean;
  /** The signed-in customer's own number, e.g. to mark "your own number". Null while loading. */
  customerNumber: string | null;
}

export type CardComponent<T extends Card = Card> = ComponentType<CardProps<T>>;

/** One entry per card `type` (contracts/api.md, Card). Types without an entry render nothing. */
export type CardRegistry = { [K in Card["type"]]?: CardComponent<Extract<Card, { type: K }>> };
