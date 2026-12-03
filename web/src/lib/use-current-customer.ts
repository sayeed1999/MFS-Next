"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, getCustomer } from "@/lib/api/client";
import type { Customer } from "@/lib/api/types";
import { errorText } from "@/lib/errors";
import { clearCustomerId, getCustomerId } from "@/lib/session";

/** Loads the stored customer. No customer chosen (or it no longer exists): back to the picker. */
export function useCurrentCustomer() {
  const router = useRouter();
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const id = getCustomerId();
    if (!id) {
      router.replace("/");
      return;
    }
    let live = true;
    getCustomer(id)
      .then((c) => live && setCustomer(c))
      .catch((e: unknown) => {
        if (!live) return;
        if (e instanceof ApiError && e.code === "CUSTOMER_NOT_FOUND") {
          clearCustomerId();
          router.replace("/");
          return;
        }
        setError(errorText(e));
      });
    return () => {
      live = false;
    };
  }, [router]);

  return { customer, error };
}
