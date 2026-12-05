// Copied from web/src/components/cards/action-info.ts; contracts/api.md is the source of truth.
import { ACTIONS, type ActionInfo } from "../settings/actions";

/** Label and icon for a contract `action` string; unknown actions fall back to a plain label. */
export function actionInfo(action: string): ActionInfo | null {
  return ACTIONS.find((a) => a.key === action) ?? null;
}

export function actionLabel(action: string): string {
  return actionInfo(action)?.label ?? action.replace(/_/g, " ");
}
