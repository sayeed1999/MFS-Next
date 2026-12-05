import { router } from "expo-router";
import { type ReactNode, useCallback, useEffect, useState } from "react";
import { BackHandler, Pressable, ScrollView, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { HeaderBrand, HeaderGlow } from "@/components/HeaderBrand";
import { BackIcon, ZapIcon } from "@/components/icons";
import { Unreachable } from "@/components/Unreachable";
import { ApiError, getCustomer, getSettings, setAutoApprove } from "@/lib/api/client";
import type { Action, Customer, Settings } from "@/lib/api/types";
import { errorText } from "@/lib/errors";
import { formatNumber } from "@/lib/format";
import { getCustomerId } from "@/lib/session";
import { ACTIONS } from "./actions";
import { ConsentSheet } from "./ConsentSheet";
import { Toggle } from "./Toggle";

type Failure = { kind: "unreachable" } | { kind: "error"; text: string };

function toFailure(e: unknown): Failure {
  return e instanceof ApiError && e.code === "NETWORK_ERROR" ? { kind: "unreachable" } : { kind: "error", text: errorText(e) };
}

/** Back to the chat: pop when the chat is below us, else replace (e.g. opened straight onto /settings). */
function backToChat() {
  if (router.canGoBack()) router.back();
  else router.replace("/chat");
}

function HowRow({ badge, children }: { badge: ReactNode; children: ReactNode }) {
  return (
    <View className="flex-row gap-2.5">
      {badge}
      <Text className="min-w-0 flex-1 text-[13px] leading-snug text-ink">{children}</Text>
    </View>
  );
}

function Badge({ bg, children }: { bg: string; children: ReactNode }) {
  return <View className={`mt-0.5 h-5 w-5 shrink-0 items-center justify-center rounded-full ${bg}`}>{children}</View>;
}

/** Small padlock drawn with Views (web SVG). */
function LockBadge() {
  return (
    <Badge bg="bg-bk-50">
      <View className="items-center" accessibilityElementsHidden importantForAccessibility="no">
        <View className="h-[5px] w-[7px] rounded-t-full border-[1.6px] border-b-0 border-bk-600" />
        <View className="h-[6px] w-[10px] rounded-[2px] bg-bk-600" />
      </View>
    </Badge>
  );
}

/** Design screen 16 with the consent sheet of screen 17 (mirrors web/src/components/settings/SettingsScreen.tsx). */
export function SettingsScreen() {
  const insets = useSafeAreaInsets();
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [settings, setSettings] = useState<Settings | null>(null);
  const [loadFailure, setLoadFailure] = useState<Failure | null>(null);
  const [saving, setSaving] = useState<Action | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [consentFor, setConsentFor] = useState<Action | null>(null);
  const [consentError, setConsentError] = useState<string | null>(null);
  const fetchAll = useCallback(() => {
    const id = getCustomerId();
    if (!id) {
      router.replace("/");
      return;
    }
    getCustomer(id)
      .then(setCustomer)
      .catch(() => {}); // the settings request below reports the same failure
    getSettings(id)
      .then((s) => setSettings(s))
      .catch((e: unknown) => {
        if (e instanceof ApiError && e.code === "CUSTOMER_NOT_FOUND") router.replace("/");
        else setLoadFailure(toFailure(e));
      });
  }, []);

  useEffect(fetchAll, [fetchAll]);

  function retry() {
    setLoadFailure(null);
    fetchAll();
  }

  // Android back: an open sheet closes first (its Modal onRequestClose = "Not now"); otherwise return to /chat.
  const sheetOpen = consentFor !== null;
  useEffect(() => {
    if (sheetOpen) return;
    const sub = BackHandler.addEventListener("hardwareBackPress", () => {
      backToChat();
      return true;
    });
    return () => sub.remove();
  }, [sheetOpen]);

  async function save(action: Action, enabled: boolean): Promise<string | null> {
    const id = getCustomerId();
    if (!id) return "No customer chosen.";
    setSaving(action);
    try {
      // Turning on carries the consent just given on the sheet; turning off needs none.
      const next = await setAutoApprove(id, action, enabled ? { enabled: true, consent: true } : { enabled: false });
      setSettings(next);
      return null;
    } catch (e) {
      return errorText(e);
    } finally {
      setSaving(null);
    }
  }

  async function toggle(action: Action, on: boolean) {
    setSaveError(null);
    if (!on) {
      setConsentError(null);
      setConsentFor(action);
      return;
    }
    const err = await save(action, false);
    if (err) setSaveError(err);
  }

  async function agree() {
    if (!consentFor) return;
    const err = await save(consentFor, true);
    if (err) setConsentError(err);
    else setConsentFor(null);
  }

  const consentAction = ACTIONS.find((a) => a.key === consentFor);

  return (
    <View className="flex-1 bg-surface">
      <View className="relative overflow-hidden bg-bk-600 px-4 pb-6" style={{ paddingTop: insets.top + 20 }}>
        <HeaderGlow />
        <HeaderBrand />
        <View className="flex-row items-center gap-3">
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Back to chat"
            onPress={backToChat}
            className="h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white/15 active:bg-white/25"
          >
            <BackIcon />
          </Pressable>
          <Text accessibilityRole="header" className="text-lg font-bold text-white">
            Settings
          </Text>
          <View className="ml-auto min-w-0 shrink items-end">
            {customer ? (
              <>
                <Text numberOfLines={1} className="text-xs text-white/80">
                  {customer.name}
                </Text>
                <Text className="text-xs text-white/60">{formatNumber(customer.number)}</Text>
              </>
            ) : null}
          </View>
        </View>
      </View>

      <ScrollView
        className="-mt-3 flex-1 rounded-t-[24px] bg-surface"
        contentContainerStyle={{ paddingHorizontal: 16, paddingTop: 20, paddingBottom: insets.bottom + 24 }}
        showsHorizontalScrollIndicator={false}
      >
        <View className="flex-row items-start gap-3 rounded-2xl border border-bk-100 bg-bk-50 p-4">
          <View className="h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-bk-500 shadow-md">
            <ZapIcon />
          </View>
          <View className="min-w-0 flex-1">
            <Text className="text-[15px] font-bold text-ink">Auto-approve direct commands</Text>
            <Text className="mt-1 text-[13px] leading-snug text-slate-600">
              When on, a one-line command with every detail, like{" "}
              <Text className="font-medium text-bk-600">“send 50tk to Tania”</Text>, skips the “confirm?” step. Your PIN is always
              asked.
            </Text>
          </View>
        </View>

        <Text accessibilityRole="header" className="mb-2 mt-6 px-1 text-xs font-semibold uppercase tracking-wider text-slate-500">
          Actions
        </Text>

        {saveError ? (
          <Text accessibilityRole="alert" className="mb-2 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-[13px] text-rose-700">
            {saveError}
          </Text>
        ) : null}

        {loadFailure?.kind === "unreachable" ? (
          <Unreachable onRetry={retry} />
        ) : loadFailure ? (
          <View accessibilityRole="alert" className="items-center rounded-2xl border border-black/5 bg-white p-5">
            <Text className="text-center text-sm font-semibold text-ink">{loadFailure.text}</Text>
            <Text className="mt-1 text-center text-xs text-slate-500">Your settings could not be loaded.</Text>
            <Pressable accessibilityRole="button" onPress={retry} className="mt-4 rounded-full bg-bk-500 px-5 py-2 active:bg-bk-600">
              <Text className="text-sm font-semibold text-white">Try again</Text>
            </Pressable>
          </View>
        ) : (
          <View className="overflow-hidden rounded-2xl border border-black/5 bg-white">
            {ACTIONS.map((a, i) => {
              const on = settings?.auto_approve[a.key] ?? false;
              return (
                <View key={a.key} className={`flex-row items-center gap-3 px-4 py-3.5 ${i > 0 ? "border-t border-black/5" : ""}`}>
                  <View className={`h-9 w-9 shrink-0 items-center justify-center rounded-xl ${a.tile}`}>{a.icon}</View>
                  <View className="min-w-0 flex-1">
                    <Text className="text-sm font-semibold text-ink">{a.label}</Text>
                    <Text className="text-xs text-slate-500">
                      {!settings ? "Loading..." : on ? "On · direct commands skip confirm" : "Off · always asks to confirm"}
                    </Text>
                  </View>
                  <Toggle
                    on={on}
                    label={`Auto-approve ${a.label}`}
                    busy={saving === a.key}
                    disabled={!settings || saving !== null}
                    onToggle={() => toggle(a.key, on)}
                  />
                </View>
              );
            })}
          </View>
        )}

        <View className="mt-6 gap-3 rounded-2xl border border-black/5 bg-white p-4">
          <Text accessibilityRole="header" className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            How it works
          </Text>
          <HowRow badge={<Badge bg="bg-emerald-100"><Text className="text-[11px] font-bold text-emerald-700">✓</Text></Badge>}>
            <Text className="font-bold">Direct command</Text> “send 50tk to Tania” skips confirm when on.
          </HowRow>
          <HowRow badge={<Badge bg="bg-slate-100"><Text className="text-[11px] font-bold text-slate-600">i</Text></Badge>}>
            <Text className="font-bold">Requests</Text> like “I want to send money”, or commands missing a detail, still ask to confirm.
          </HowRow>
          <HowRow badge={<LockBadge />}>
            Your <Text className="font-bold">PIN is always required.</Text> Settings are kept separately for each demo customer.
          </HowRow>
        </View>
      </ScrollView>

      {consentAction ? (
        <ConsentSheet
          action={consentAction}
          busy={saving === consentAction.key}
          error={consentError}
          onNotNow={() => setConsentFor(null)}
          onAgree={agree}
        />
      ) : null}
    </View>
  );
}
