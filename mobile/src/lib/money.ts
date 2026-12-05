// Copied from web/src/lib/money.ts; contracts/api.md is the source of truth.
/** Poisha (integer) to display text, e.g. 64722 -> "৳647.22". */
export function formatMoney(poisha: number): string {
  const negative = poisha < 0;
  const abs = Math.abs(Math.round(poisha));
  const taka = Math.floor(abs / 100).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const paisa = (abs % 100).toString().padStart(2, "0");
  return `${negative ? "-" : ""}৳${taka}.${paisa}`;
}
