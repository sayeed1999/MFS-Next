// Mirrors web/src/lib/use-current-customer.ts (expo-router instead of next/navigation, plus reload).
import { router } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { ApiError, getCustomer } from "@/lib/api/client";
import type { Customer } from "@/lib/api/types";
import { clearCustomerId, getCustomerId } from "@/lib/session";

/** Loads the stored customer. No customer chosen (or it no longer exists): back to the picker. */
export function useCurrentCustomer() {
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const id = getCustomerId();
    if (!id) {
      router.replace("/");
      return;
    }
    let live = true;
    getCustomer(id)
      .then((c) => {
        if (!live) return;
        setCustomer(c);
        setError(null);
      })
      .catch(async (e: unknown) => {
        if (!live) return;
        if (e instanceof ApiError && e.code === "CUSTOMER_NOT_FOUND") {
          await clearCustomerId();
          router.replace("/");
          return;
        }
        setError(e);
      });
    return () => {
      live = false;
    };
  }, [attempt]);

  const reload = useCallback(() => {
    setError(null);
    setAttempt((n) => n + 1);
  }, []);

  return { customer, error, reload };
}
