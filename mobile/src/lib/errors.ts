// Copied from web/src/lib/errors.ts; contracts/api.md is the source of truth.
import { ApiError } from "@/lib/api/client";

/** User-facing text for a failed request, in the contract error format. */
export function errorText(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.code === "MFS_UNAVAILABLE") return "The demo bank is not reachable.";
    if (e.code.startsWith("AI_PROVIDER_")) return "The assistant is unavailable, try again.";
    if (e.code === "NETWORK_ERROR") return "The demo is not reachable. Check the Wi-Fi and try again.";
    return e.message || "Something went wrong.";
  }
  return "Something went wrong.";
}
