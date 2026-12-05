// Copied from web/src/components/cards/processing.ts; contracts/api.md is the source of truth.
/** Time each processing step takes to reveal (T-16: about 600 ms each). */
export const STEP_MS = 600;

/** Seconds until a processing card with `steps` steps has shown every result. */
export function processingSeconds(steps: number): number {
  return (steps * STEP_MS) / 1000 + 0.3;
}
