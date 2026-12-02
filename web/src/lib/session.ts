const KEY = "mfs.customer_id";

export function getCustomerId(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(KEY);
}

export function setCustomerId(id: string): void {
  window.localStorage.setItem(KEY, id);
}

export function clearCustomerId(): void {
  window.localStorage.removeItem(KEY);
}
