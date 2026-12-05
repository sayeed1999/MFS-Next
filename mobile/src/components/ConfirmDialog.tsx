import type { ReactNode } from "react";
import { Modal, Pressable, Text, View } from "react-native";

interface Props {
  title: string;
  body: ReactNode;
  icon?: ReactNode;
  cancelLabel: string;
  confirmLabel: string;
  busy?: boolean;
  error?: string | null;
  onCancel: () => void;
  onConfirm: () => void;
}

/** Centered modal sheet in the style of design screen 17 (mirrors web/src/components/ConfirmDialog.tsx). */
export function ConfirmDialog({ title, body, icon, cancelLabel, confirmLabel, busy, error, onCancel, onConfirm }: Props) {
  return (
    <Modal transparent visible animationType="fade" statusBarTranslucent onRequestClose={busy ? () => {} : onCancel}>
      <View className="flex-1 justify-center px-5">
        <Pressable
          accessibilityLabel="Close"
          className="absolute inset-0 bg-scrim/55"
          onPress={busy ? undefined : onCancel}
        />
        <View accessibilityViewIsModal className="w-full rounded-dialog bg-white p-6 shadow-2xl">
          {icon ? (
            <View className="mx-auto h-14 w-14 items-center justify-center rounded-2xl bg-bk-500 shadow-lg">{icon}</View>
          ) : null}
          <Text accessibilityRole="header" className="mt-4 text-center text-lg font-bold leading-snug text-ink">
            {title}
          </Text>
          <View>{typeof body === "string" ? <Text className="mt-2 text-center text-sm text-slate-500">{body}</Text> : body}</View>
          {error ? (
            <Text accessibilityRole="alert" className="mt-3 rounded-xl bg-rose-50 px-3 py-2 text-center text-[13px] text-rose-700">
              {error}
            </Text>
          ) : null}
          <View className="mt-5 flex-row gap-3">
            <Pressable
              accessibilityRole="button"
              onPress={onCancel}
              disabled={busy}
              className={`flex-1 items-center rounded-2xl bg-slate-100 py-3.5 active:bg-slate-200 ${busy ? "opacity-60" : ""}`}
            >
              <Text className="text-sm font-semibold text-slate-600">{cancelLabel}</Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              onPress={onConfirm}
              disabled={busy}
              className={`flex-[1.4] items-center rounded-2xl bg-bk-500 py-3.5 shadow-lg active:scale-[.98] ${busy ? "opacity-70" : ""}`}
            >
              <Text className="text-sm font-semibold text-white">{busy ? "Please wait..." : confirmLabel}</Text>
            </Pressable>
          </View>
        </View>
      </View>
    </Modal>
  );
}
