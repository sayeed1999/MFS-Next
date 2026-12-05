// Copied from web/src/lib/format.ts; contracts/api.md is the source of truth.
const TZ = "Asia/Dhaka";

/** "01711234567" -> "01711-234567". */
export function formatNumber(n: string): string {
  return /^\d{11}$/.test(n) ? `${n.slice(0, 5)}-${n.slice(5)}` : n;
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]!.toUpperCase())
    .join("");
}

export function firstName(name: string): string {
  return name.trim().split(/\s+/)[0] ?? name;
}

/** Greeting by the browser's local time. */
export function greeting(now: Date = new Date()): string {
  const h = now.getHours();
  if (h < 12) return "Good morning";
  if (h < 17) return "Good afternoon";
  return "Good evening";
}

function parts(iso: string): { time: string; day: string; month: string; year: string } | null {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  const time = new Intl.DateTimeFormat("en-US", { timeZone: TZ, hour: "numeric", minute: "2-digit", hour12: true }).format(d);
  const dp = new Intl.DateTimeFormat("en-GB", { timeZone: TZ, day: "numeric", month: "short", year: "numeric" }).formatToParts(d);
  const get = (t: string) => dp.find((p) => p.type === t)?.value ?? "";
  return { time, day: get("day"), month: get("month"), year: get("year") };
}

/** "9:41 PM, 1 Dec 2026" */
export function formatDateTime(iso: string): string {
  const p = parts(iso);
  return p ? `${p.time}, ${p.day} ${p.month} ${p.year}` : iso;
}

/** "28 Nov, 6:42 PM" */
export function formatShortDateTime(iso: string): string {
  const p = parts(iso);
  return p ? `${p.day} ${p.month}, ${p.time}` : iso;
}

/** "1 Dec 2026, 9:46 PM" (receipts) */
export function formatReceiptDateTime(iso: string): string {
  const p = parts(iso);
  return p ? `${p.day} ${p.month} ${p.year}, ${p.time}` : iso;
}
