// The only place that reads environment variables.
// EXPO_PUBLIC_* values are inlined into the bundle at start/build time.
export const config = {
  apiUrl: process.env.EXPO_PUBLIC_API_URL ?? "http://10.0.2.2:8001",
} as const;
