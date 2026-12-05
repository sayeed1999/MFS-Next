import { ActivityIndicator, Pressable, Text, View } from "react-native";
import type { DemoCustomer } from "@/lib/api/types";
import { formatNumber, initials } from "@/lib/format";
import { formatMoney } from "@/lib/money";

// Avatar colours from design screen 01, assigned by list position (mirrors web/src/components/picker/CustomerRow.tsx).
const AVATARS = [
  "bg-bk-500", "bg-sky-500", "bg-amber-500", "bg-emerald-500", "bg-violet-500",
  "bg-rose-500", "bg-teal-500", "bg-indigo-500", "bg-orange-500", "bg-cyan-600",
  "bg-pink-400", "bg-lime-600", "bg-fuchsia-500", "bg-blue-600", "bg-purple-600",
  "bg-slate-600", "bg-red-500", "bg-yellow-600", "bg-emerald-700", "bg-stone-500",
];

interface Props {
  customer: DemoCustomer;
  index: number;
  current: boolean;
  busy: boolean;
  disabled: boolean;
  onPick: () => void;
}

/** One demo customer: initials, name, number, PIN, balance. */
export function CustomerRow({ customer, index, current, busy, disabled, onPick }: Props) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${customer.name}, ${formatNumber(customer.number)}, balance ${formatMoney(customer.balance_poisha)}`}
      accessibilityState={{ disabled, busy, selected: current }}
      onPress={onPick}
      disabled={disabled}
      className={`mb-2 flex-row items-center gap-3 rounded-2xl border bg-white px-3 py-2.5 shadow-sm active:bg-bk-50 ${
        current ? "border-bk-500/40" : "border-black/5"
      }`}
    >
      <View className={`h-10 w-10 shrink-0 items-center justify-center rounded-full ${AVATARS[index % AVATARS.length]}`}>
        <Text className="text-sm font-bold text-white">{initials(customer.name)}</Text>
      </View>
      <View className="min-w-0 flex-1">
        <Text numberOfLines={1} className="text-[15px] font-semibold text-ink">
          {customer.name}
        </Text>
        <Text numberOfLines={1} className="text-xs text-slate-500">
          {formatNumber(customer.number)} · PIN {customer.demo_pin}
        </Text>
      </View>
      {busy ? (
        <ActivityIndicator accessibilityLabel="Starting chat" color="#E2136E" />
      ) : (
        <Text className="shrink-0 text-right text-sm font-semibold text-ink" style={{ fontVariant: ["tabular-nums"] }}>
          {formatMoney(customer.balance_poisha)}
        </Text>
      )}
    </Pressable>
  );
}
