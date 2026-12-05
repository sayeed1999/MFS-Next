import { useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { getApiUrl, setApiUrl } from "@/lib/session";

interface Props {
  /** Re-sends the request that failed. */
  onRetry: () => void;
}

/** "The demo is not reachable" (R-11): Try again, or point the app at another server address. */
export function Unreachable({ onRetry }: Props) {
  const [editing, setEditing] = useState(false);
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  function openEditor() {
    setUrl(getApiUrl());
    setError(null);
    setEditing(true);
  }

  async function save() {
    setSaving(true);
    try {
      await setApiUrl(url);
      setEditing(false);
      setError(null);
      onRetry();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "That server address is not valid.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <View accessibilityRole="alert" className="rounded-3xl border border-rose-100 bg-white p-5 shadow-sm">
      <Text className="text-base font-bold text-ink">The demo is not reachable</Text>
      <Text className="mt-1 text-sm leading-relaxed text-slate-500">
        Check that this phone is on the same Wi-Fi as the demo computer, then try again.
      </Text>
      <Text numberOfLines={1} className="mt-2 text-xs text-slate-400">
        Server: {getApiUrl()}
      </Text>

      <Pressable
        accessibilityRole="button"
        onPress={onRetry}
        className="mt-4 items-center rounded-2xl bg-bk-500 py-3.5 active:bg-bk-600"
      >
        <Text className="text-sm font-semibold text-white">Try again</Text>
      </Pressable>

      {editing ? (
        <View className="mt-4">
          <Text className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">Server address</Text>
          <TextInput
            value={url}
            onChangeText={setUrl}
            autoCapitalize="none"
            autoCorrect={false}
            keyboardType="url"
            placeholder="http://192.168.1.20:8001"
            accessibilityLabel="Server address"
            className="rounded-2xl border border-slate-200 bg-surface px-4 py-3 text-sm text-ink"
            onSubmitEditing={save}
          />
          {error ? <Text className="mt-1.5 text-xs text-rose-700">{error}</Text> : null}
          <View className="mt-3 flex-row gap-3">
            <Pressable
              accessibilityRole="button"
              onPress={() => setEditing(false)}
              className="flex-1 items-center rounded-2xl bg-slate-100 py-3 active:bg-slate-200"
            >
              <Text className="text-sm font-semibold text-slate-600">Cancel</Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              onPress={save}
              disabled={saving}
              className={`flex-1 items-center rounded-2xl bg-bk-500 py-3 active:bg-bk-600 ${saving ? "opacity-70" : ""}`}
            >
              <Text className="text-sm font-semibold text-white">{saving ? "Saving..." : "Save"}</Text>
            </Pressable>
          </View>
        </View>
      ) : (
        <Pressable accessibilityRole="button" onPress={openEditor} className="mt-3 items-center py-2">
          <Text className="text-sm font-semibold text-bk-600">Change server address</Text>
        </Pressable>
      )}
    </View>
  );
}
