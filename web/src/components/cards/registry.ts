import { createElement, type ReactNode } from "react";
import { BalanceCard } from "./BalanceCard";
import { CancelledCard } from "./CancelledCard";
import { HelpCard } from "./HelpCard";
import { MatchesCard } from "./MatchesCard";
import { NoAccountCard } from "./NoAccountCard";
import { PinRequestCard } from "./PinRequestCard";
import { ProcessingCard } from "./ProcessingCard";
import { ReceiptCard } from "./ReceiptCard";
import { SummaryCard } from "./SummaryCard";
import { TransactionsCard } from "./TransactionsCard";
import type { CardComponent, CardProps, CardRegistry } from "./types";

// One entry per card type; the message list never changes.
export const cardRegistry: CardRegistry = {
  help: HelpCard,
  balance: BalanceCard,
  transactions: TransactionsCard,
  matches: MatchesCard,
  no_account: NoAccountCard,
  summary: SummaryCard,
  cancelled: CancelledCard,
  pin_request: PinRequestCard,
  processing: ProcessingCard,
  receipt: ReceiptCard,
};

/** The card element for `props.card`, or null when its type has no registered component. */
export function renderCard(props: CardProps): ReactNode | null {
  const component = cardRegistry[props.card.type] as CardComponent | undefined;
  return component ? createElement(component, props) : null;
}
