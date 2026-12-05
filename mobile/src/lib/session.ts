// Demo "session" (docs/architecture.md sections 1 and 6).
// Persisted in AsyncStorage: the chosen customer and the server address override.
// In memory only: the conversation id, so every cold start begins a fresh chat.
// The only file that touches AsyncStorage.
import AsyncStorage from "@react-native-async-storage/async-storage";
import { config } from "@/lib/config";
import { logger } from "@/lib/logger";

const CUSTOMER_KEY = "mfs.customer_id";
const API_URL_KEY = "mfs.api_url";

let customerId: string | null = null;
let apiUrlOverride: string | null = null;
let conversationId: string | null = null;
let loaded: Promise<void> | null = null;

const listeners = new Set<() => void>();

/** For useSyncExternalStore: re-render when the session changes. */
export function subscribeSession(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function notify(): void {
  listeners.forEach((l) => l());
}

/** Reads the stored values once. Await it before the first screen renders. */
export function loadSession(): Promise<void> {
  loaded ??= AsyncStorage.multiGet([CUSTOMER_KEY, API_URL_KEY])
    .then((pairs) => {
      const values = new Map(pairs);
      customerId = values.get(CUSTOMER_KEY) ?? null;
      apiUrlOverride = normalizeApiUrl(values.get(API_URL_KEY) ?? null);
    })
    .catch(() => {
      logger.warn("session load failed");
    });
  return loaded;
}

async function persist(key: string, value: string | null): Promise<void> {
  try {
    if (value === null) await AsyncStorage.removeItem(key);
    else await AsyncStorage.setItem(key, value);
  } catch {
    logger.warn("session write failed", { key });
  }
}

export function getCustomerId(): string | null {
  return customerId;
}

export async function setCustomerId(id: string): Promise<void> {
  customerId = id;
  conversationId = null;
  notify();
  await persist(CUSTOMER_KEY, id);
}

/** Forget the chosen customer and their conversation. */
export async function clearCustomerId(): Promise<void> {
  customerId = null;
  conversationId = null;
  notify();
  await persist(CUSTOMER_KEY, null);
}

export function getConversationId(): string | null {
  return conversationId;
}

export function setConversationId(id: string): void {
  conversationId = id;
  notify();
}

export function clearConversationId(): void {
  conversationId = null;
  notify();
}

/** Trimmed, http(s) only, no trailing slash; null when not a valid server address. */
export function normalizeApiUrl(raw: string | null): string | null {
  if (raw === null) return null;
  const url = raw.trim().replace(/\/+$/, "");
  if (!/^https?:\/\/[^\s/]+/i.test(url)) return null;
  return url;
}

/** The server address in use: the saved override, else EXPO_PUBLIC_API_URL / the default. */
export function getApiUrl(): string {
  return apiUrlOverride ?? config.apiUrl;
}

/** Saves the server address. Throws when it does not start with http:// or https://. */
export async function setApiUrl(raw: string): Promise<string> {
  const url = normalizeApiUrl(raw);
  if (url === null) throw new Error("The server address must start with http:// or https://.");
  apiUrlOverride = url;
  notify();
  await persist(API_URL_KEY, url);
  return url;
}
