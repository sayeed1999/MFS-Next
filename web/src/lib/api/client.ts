import { config } from "@/lib/config";
import { logger } from "@/lib/logger";
import type {
  Action,
  ChatReply,
  Customer,
  CustomerList,
  ErrorBody,
  Settings,
} from "./types";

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

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const url = `${config.apiUrl}${path}`;
  let res: Response;
  try {
    res = await fetch(url, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    logger.warn("api network error", { method, path });
    throw new ApiError(0, "NETWORK_ERROR", "Cannot reach the assistant service.");
  }
  if (!res.ok) {
    let parsed: ErrorBody | null = null;
    try {
      parsed = (await res.json()) as ErrorBody;
    } catch {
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
  return (await res.json()) as T;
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
