// Demo "session": the chosen customer and their open conversation live in localStorage (docs/architecture.md section 6).
const CUSTOMER_KEY = "mfs.customer_id";
const CONVERSATION_KEY = "mfs.conversation_id";

const listeners = new Set<() => void>();

/** For useSyncExternalStore: re-render when the stored customer or conversation changes. */
export function subscribeSession(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function notify(): void {
  listeners.forEach((l) => l());
}

function read(key: string): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(key);
}

export function getCustomerId(): string | null {
  return read(CUSTOMER_KEY);
}

export function setCustomerId(id: string): void {
  window.localStorage.setItem(CUSTOMER_KEY, id);
  notify();
}

export function getConversationId(): string | null {
  return read(CONVERSATION_KEY);
}

export function setConversationId(id: string): void {
  window.localStorage.setItem(CONVERSATION_KEY, id);
  notify();
}

export function clearConversationId(): void {
  window.localStorage.removeItem(CONVERSATION_KEY);
  notify();
}

/** Forget the chosen customer and their conversation. */
export function clearCustomerId(): void {
  window.localStorage.removeItem(CUSTOMER_KEY);
  window.localStorage.removeItem(CONVERSATION_KEY);
  notify();
}
