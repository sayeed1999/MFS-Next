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

// One entry per card type, same keys as web/src/components/cards/registry.ts.
// The message list never changes when a card type is added.
// matches, no_account, summary and cancelled are generic over `action` (T-25 reuses them).
export const cardRegistry: CardRegistry = {
  help: HelpCard,
  balance: BalanceCard,
  transactions: TransactionsCard,
  matches: MatchesCard,
  no_account: NoAccountCard,
  summary: SummaryCard,
  pin_request: PinRequestCard,
  processing: ProcessingCard,
  receipt: ReceiptCard,
  cancelled: CancelledCard,
};

/** The card element for `props.card`, or null when its type has no registered component. */
export function renderCard(props: CardProps): ReactNode | null {
  const component = cardRegistry[props.card.type] as CardComponent | undefined;
  return component ? createElement(component, props) : null;
}
