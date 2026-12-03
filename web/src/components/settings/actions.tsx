import type { ReactNode } from "react";
import type { Action } from "@/lib/api/types";

export interface ActionInfo {
  key: Action;
  label: string;
  example: string;
  tile: string;
  icon: ReactNode;
}

const svg = (children: ReactNode) => (
  <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
);

// Order and look from design screen 16.
export const ACTIONS: ActionInfo[] = [
  {
    key: "send_money",
    label: "Send money",
    example: "send 50tk to Tania",
    tile: "bg-fuchsia-100 text-fuchsia-600 dark:bg-fuchsia-500/15 dark:text-fuchsia-300",
    icon: svg(<><path d="M22 2L11 13" /><path d="M22 2l-7 20-4-9-9-4z" /></>),
  },
  {
    key: "cash_out",
    label: "Cash out",
    example: "cash out 500 at Mirpur Telecom",
    tile: "bg-bk-50 text-bk-600 dark:bg-bk-500/15 dark:text-bk-200",
    icon: svg(<path d="M3 9l1.5-5h15L21 9M4 9v11h16V9M3 9h18M9 20v-6h6v6" />),
  },
  {
    key: "mobile_recharge",
    label: "Mobile recharge",
    example: "recharge 50 to my number",
    tile: "bg-violet-100 text-violet-600 dark:bg-violet-500/15 dark:text-violet-300",
    icon: svg(<><rect x="6" y="2" width="12" height="20" rx="3" /><path d="M11 18h2" /></>),
  },
];
