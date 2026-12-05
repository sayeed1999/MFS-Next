import { Link, router } from "expo-router";
import { useEffect, useRef, useState } from "react";
import { Pressable, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import type { Customer } from "@/lib/api/types";
import { formatNumber, initials } from "@/lib/format";
import { formatMoney } from "@/lib/money";
import { HeaderBrand, HeaderGlow } from "./HeaderBrand";
import { SlidersIcon } from "./icons";

interface Props {
  customer: Customer | null;
  /** Latest balance from a chat reply; falls back to the customer's balance. */
  balancePoisha?: number | null;
  error?: string | null;
}

/** Counts from the last shown value to `target` (e.g. after a receipt), instead of jumping. */
function useTween(target: number | null, ms = 900): number | null {
  const [shown, setShown] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    if (target === null) return;
    const start = from.current ?? target;
    const t0 = Date.now();
    let raf = requestAnimationFrame(function step() {
      const p = start === target ? 1 : Math.min(1, (Date.now() - t0) / ms);
      const v = Math.round(start + (target - start) * (1 - (1 - p) ** 3));
      from.current = v;
      setShown(v);
      if (p < 1) raf = requestAnimationFrame(step);
    });
    return () => cancelAnimationFrame(raf);
  }, [target, ms]);
  return target === null ? null : shown;
}

/** Chat header (mirrors web/src/components/Header.tsx): who I am (tap to switch), balance, settings. */
export function Header({ customer, balancePoisha, error }: Props) {
  const insets = useSafeAreaInsets();
  const balance = useTween(balancePoisha ?? customer?.balance_poisha ?? null);
  return (
    <View className="relative overflow-hidden bg-bk-600 px-4 pb-4" style={{ paddingTop: insets.top + 20 }}>
      <HeaderGlow />
      <HeaderBrand />
      <View className="flex-row items-center gap-3">
        {/* Switch replaces the chat with the picker; the next pick starts a new conversation (R-02). */}
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Switch customer"
          onPress={() => router.replace("/")}
          className="min-w-0 flex-1 flex-row items-center gap-3 rounded-2xl active:bg-white/10"
        >
          <View className="h-10 w-10 shrink-0 items-center justify-center rounded-full border-2 border-white/40 bg-white/20">
            <Text className="text-sm font-bold text-white">{customer ? initials(customer.name) : ""}</Text>
          </View>
          <View className="min-w-0 flex-1">
            {customer ? (
              <>
                <Text numberOfLines={1} className="text-[15px] font-semibold leading-tight text-white">
                  {customer.name}
                </Text>
                <View className="flex-row items-center">
                  <Text className="text-xs text-white/75">{formatNumber(customer.number)}</Text>
                  <View className="ml-1 rounded-full bg-white/20 px-1.5">
                    <Text className="text-[10px] font-medium text-white">Switch</Text>
                  </View>
                </View>
              </>
            ) : error ? (
              <Text className="text-xs text-white/85">{error}</Text>
            ) : (
              <View accessibilityLabel="Loading account" className="h-4 w-28 rounded bg-white/25" />
            )}
          </View>
        </Pressable>
        <View className="items-end">
          <Text className="text-[10px] uppercase tracking-widest text-white/70">Balance</Text>
          <Text className="text-base font-bold text-white">{balance === null ? "..." : formatMoney(balance)}</Text>
        </View>
        <Link href="/settings" asChild>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Settings"
            className="h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white/15 active:bg-white/25"
          >
            <SlidersIcon />
          </Pressable>
        </Link>
      </View>
    </View>
  );
}
