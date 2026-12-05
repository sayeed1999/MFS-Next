// Copied from web/src/lib/api/client.ts; contracts/api.md is the source of truth.
// Mobile changes: the base URL comes from getApiUrl() (runtime override, else config.apiUrl),
// and every request aborts after 60 s as NETWORK_ERROR.
import { logger } from "@/lib/logger";
import { getApiUrl } from "@/lib/session";
import type {
  Action,
  ChatReply,
  Customer,
  CustomerList,
  ErrorBody,
  Settings,
} from "./types";

/** The assistant may retry the LLM, so allow a slow reply (docs/architecture.md section 1). */
export const REQUEST_TIMEOUT_MS = 60_000;

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown[];
  constructor(status: number, code: string, message: string, details: unknown[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

function networkError(method: string, path: string, timedOut: boolean): ApiError {
  logger.warn("api network error", { method, path, timed_out: timedOut });
  return new ApiError(0, "NETWORK_ERROR", "Cannot reach the assistant service.");
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const url = `${getApiUrl()}${path}`;
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, REQUEST_TIMEOUT_MS);
  try {
    let res: Response;
    try {
      res = await fetch(url, {
        method,
        headers: body === undefined ? undefined : { "Content-Type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: controller.signal,
      });
    } catch {
      throw networkError(method, path, timedOut);
    }
    if (!res.ok) {
      let parsed: ErrorBody | null = null;
      try {
        parsed = (await res.json()) as ErrorBody;
      } catch {
        if (timedOut) throw networkError(method, path, true);
        parsed = null;
      }
      const e = parsed?.error;
      logger.warn("api error", { method, path, status: res.status, code: e?.code });
      throw new ApiError(
        res.status,
        e?.code ?? "INTERNAL_ERROR",
        e?.message ?? "Something went wrong.",
        e?.details ?? [],
      );
    }
    try {
      return (await res.json()) as T;
    } catch {
      if (timedOut) throw networkError(method, path, true);
      throw new ApiError(res.status, "INTERNAL_ERROR", "Something went wrong.");
    }
  } finally {
    clearTimeout(timer);
  }
}

const enc = encodeURIComponent;

export const getHealth = () => request<{ status: "ok" }>("GET", "/health");
export const listCustomers = () => request<CustomerList>("GET", "/v1/customers");
export const getCustomer = (customerId: string) =>
  request<Customer>("GET", `/v1/customers/${enc(customerId)}`);
export const getSettings = (customerId: string) =>
  request<Settings>("GET", `/v1/customers/${enc(customerId)}/settings`);
export const setAutoApprove = (
  customerId: string,
  action: Action,
  body: { enabled: boolean; consent?: boolean },
) =>
  request<Settings>(
    "PUT",
    `/v1/customers/${enc(customerId)}/settings/auto-approve/${enc(action)}`,
    body,
  );
export const resetDemo = () => request<{ status: "reset" }>("POST", "/v1/demo/reset");
export const createConversation = (customerId: string) =>
  request<ChatReply>("POST", "/v1/conversations", { customer_id: customerId });
export const sendMessage = (conversationId: string, text: string) =>
  request<ChatReply>("POST", `/v1/conversations/${enc(conversationId)}/messages`, { text });
export const sendPin = (conversationId: string, pin: string) =>
  request<ChatReply>("POST", `/v1/conversations/${enc(conversationId)}/pin`, { pin });
