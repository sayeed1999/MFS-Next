import { router } from "expo-router";
import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { ActivityIndicator, Pressable, SectionList, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { AppLogo } from "@/components/AppLogo";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { ResetIcon } from "@/components/icons";
import { Unreachable } from "@/components/Unreachable";
import { ApiError, createConversation, getCustomer, listCustomers, resetDemo } from "@/lib/api/client";
import type { Agent, CustomerList, DemoCustomer } from "@/lib/api/types";
import { errorText } from "@/lib/errors";
import { formatNumber } from "@/lib/format";
import { logger } from "@/lib/logger";
import { clearCustomerId, getCustomerId, setConversationId, setCustomerId, subscribeSession } from "@/lib/session";
import { CustomerRow } from "./CustomerRow";
import { Splash } from "./Splash";

type Failure = { kind: "unreachable" } | { kind: "error"; text: string };
type Resume = "idle" | "running" | "unreachable";
type Item = { kind: "customer"; customer: DemoCustomer; index: number } | { kind: "agent"; agent: Agent; first: boolean; last: boolean };
interface Section {
  key: "customers" | "agents";
  title: string;
  data: Item[];
}

// The launch rule runs once per app start; "Switch" later lands on the picker without resuming.
let launchChecked = false;

const isUnreachable = (e: unknown) => e instanceof ApiError && (e.code === "NETWORK_ERROR" || e.status === 503);

function toFailure(e: unknown): Failure {
  return e instanceof ApiError && e.code === "NETWORK_ERROR" ? { kind: "unreachable" } : { kind: "error", text: errorText(e) };
}

function ListSkeleton() {
  return (
    <View accessibilityLabel="Loading demo customers">
      {Array.from({ length: 6 }, (_, i) => (
        <View key={i} className="mb-2 flex-row items-center gap-3 rounded-2xl border border-black/5 bg-white px-3 py-2.5">
          <View className="h-10 w-10 rounded-full bg-slate-200" />
          <View className="flex-1 gap-1.5">
            <View className="h-3.5 w-32 rounded bg-slate-200" />
            <View className="h-3 w-40 rounded bg-slate-100" />
          </View>
        </View>
      ))}
    </View>
  );
}

function ErrorCard({ text, hint, onRetry }: { text: string; hint: string; onRetry: () => void }) {
  return (
    <View accessibilityRole="alert" className="items-center rounded-2xl border border-black/5 bg-white p-5">
      <Text className="text-center text-sm font-semibold text-ink">{text}</Text>
      <Text className="mt-1 text-center text-xs text-slate-500">{hint}</Text>
      <Pressable accessibilityRole="button" onPress={onRetry} className="mt-4 rounded-full bg-bk-500 px-5 py-2 active:bg-bk-600">
        <Text className="text-sm font-semibold text-white">Try again</Text>
      </Pressable>
    </View>
  );
}

/** Design screen 01 (mirrors web/src/components/picker/CustomerPicker.tsx). */
export function CustomerPicker() {
  const insets = useSafeAreaInsets();
  const storedId = useSyncExternalStore(subscribeSession, getCustomerId, getCustomerId);
  const [data, setData] = useState<CustomerList | null>(null);
  const [loadFailure, setLoadFailure] = useState<Failure | null>(null);
  const [resume, setResume] = useState<Resume>(() => (!launchChecked && getCustomerId() ? "running" : "idle"));
  const [picking, setPicking] = useState<string | null>(null);
  const [pickError, setPickError] = useState<string | null>(null);
  const [confirmReset, setConfirmReset] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [resetError, setResetError] = useState<string | null>(null);

  const load = useCallback(
    () =>
      listCustomers()
        .then((d) => {
          setData(d);
          setLoadFailure(null);
        })
        .catch((e: unknown) => setLoadFailure(toFailure(e))),
    [],
  );

  /** Launch rule: reopen the stored customer's chat with a new conversation. */
  const resumeStored = useCallback(
    (id: string) =>
      getCustomer(id)
        .then(() => createConversation(id))
        .then((reply) => {
          setConversationId(reply.conversation_id);
          router.replace("/chat");
        })
        .catch(async (e: unknown) => {
          if (e instanceof ApiError && e.code === "CUSTOMER_NOT_FOUND") {
            logger.info("stored customer not found, back to picker");
            await clearCustomerId();
            setResume("idle");
          } else if (isUnreachable(e)) {
            setResume("unreachable");
          } else {
            setPickError(errorText(e));
            setResume("idle");
          }
        }),
    [],
  );

  useEffect(() => {
    load();
    if (launchChecked) return;
    launchChecked = true;
    const id = getCustomerId();
    if (id) resumeStored(id);
  }, [load, resumeStored]);

  function retryLoad() {
    setLoadFailure(null);
    setData(null);
    load();
  }

  function retryResume() {
    const id = getCustomerId();
    retryLoad();
    if (id) {
      setResume("running");
      resumeStored(id);
    } else setResume("idle");
  }

  async function pick(c: DemoCustomer) {
    setPicking(c.customer_id);
    setPickError(null);
    try {
      // A new conversation every time: switching drops any unfinished action (R-02).
      const reply = await createConversation(c.customer_id);
      await setCustomerId(c.customer_id);
      setConversationId(reply.conversation_id);
      router.replace("/chat");
    } catch (e) {
      setPickError(errorText(e));
    } finally {
      setPicking(null);
    }
  }

  async function reset() {
    setResetting(true);
    setResetError(null);
    try {
      await resetDemo();
      await clearCustomerId();
      setConfirmReset(false);
      setData(null);
      await load();
    } catch (e) {
      setResetError(errorText(e));
    } finally {
      setResetting(false);
    }
  }

  const customers = data?.customers ?? [];
  const agents = data?.agents ?? [];
  const sections: Section[] =
    data && customers.length > 0
      ? [
          {
            key: "customers",
            title: `${customers.length} demo customers`,
            data: customers.map((customer, index) => ({ kind: "customer", customer, index })),
          },
          ...(agents.length > 0
            ? [
                {
                  key: "agents" as const,
                  title: `${agents.length} demo agents (cash-out points)`,
                  data: agents.map((agent, i): Item => ({ kind: "agent", agent, first: i === 0, last: i === agents.length - 1 })),
                },
              ]
            : []),
        ]
      : [];

  const empty =
    resume === "unreachable" ? (
      <Unreachable onRetry={retryResume} />
    ) : loadFailure?.kind === "unreachable" ? (
      <Unreachable onRetry={retryLoad} />
    ) : loadFailure ? (
      <ErrorCard text={loadFailure.text} hint="The demo customers could not be loaded." onRetry={retryLoad} />
    ) : !data ? (
      <ListSkeleton />
    ) : (
      <Text className="rounded-2xl border border-black/5 bg-white p-5 text-center text-sm text-slate-500">
        No demo customers yet. Reset the demo to load them.
      </Text>
    );

  return (
    <View className="flex-1 bg-surface">
      <View className="relative overflow-hidden bg-bk-600 px-5 pb-8" style={{ paddingTop: insets.top + 32 }}>
        <View pointerEvents="none" className="absolute -right-16 -top-20 h-56 w-56 rounded-full bg-white/10" />
        <View pointerEvents="none" className="absolute -bottom-24 -left-10 h-48 w-48 rounded-full bg-fuchsia-400/30" />
        <View className="flex-row items-center gap-2.5">
          <AppLogo size="lg" />
          <View className="shrink">
            <Text className="text-lg font-bold leading-tight tracking-tight text-white">MFS Next</Text>
            <Text className="text-[11px] font-medium text-white/75">Next-Generation MFS</Text>
          </View>
          <View className="ml-auto shrink-0 rounded-full bg-white/20 px-2.5 py-1">
            <Text className="text-[11px] font-medium text-white">Demo · no real money</Text>
          </View>
        </View>
        <Text accessibilityRole="header" className="mt-6 text-[26px] font-bold leading-tight text-white">
          Who are you today?
        </Text>
        <Text className="mt-1.5 text-sm text-white/80">
          Pick a demo customer to start chatting. Switching later cancels any unfinished action and starts a new chat.
        </Text>
      </View>

      <SectionList<Item, Section>
        className="-mt-4 flex-1 rounded-t-dialog bg-surface"
        contentContainerStyle={{ paddingHorizontal: 16, paddingTop: 20, paddingBottom: insets.bottom + 24 }}
        sections={resume === "unreachable" ? [] : sections}
        keyExtractor={(item) => (item.kind === "customer" ? item.customer.customer_id : item.agent.agent_id)}
        stickySectionHeadersEnabled={false}
        showsHorizontalScrollIndicator={false}
        alwaysBounceHorizontal={false}
        ListHeaderComponent={
          pickError ? (
            <Text accessibilityRole="alert" className="mb-3 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {pickError}
            </Text>
          ) : undefined
        }
        ListEmptyComponent={empty}
        renderSectionHeader={({ section }) =>
          section.key === "customers" ? (
            <View className="mb-3 flex-row items-center justify-between px-1">
              <Text accessibilityRole="header" className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                {section.title}
              </Text>
              {customers[0] ? (
                <View className="rounded-full bg-bk-50 px-2 py-0.5">
                  <Text className="text-[11px] font-semibold text-bk-600">Demo PIN {customers[0].demo_pin}</Text>
                </View>
              ) : null}
            </View>
          ) : (
            <Text accessibilityRole="header" className="mb-2 mt-4 px-1 text-xs font-semibold uppercase tracking-wider text-slate-500">
              {section.title}
            </Text>
          )
        }
        renderItem={({ item }) =>
          item.kind === "customer" ? (
            <CustomerRow
              customer={item.customer}
              index={item.index}
              current={item.customer.customer_id === storedId}
              busy={picking === item.customer.customer_id}
              disabled={picking !== null || resume === "running"}
              onPick={() => pick(item.customer)}
            />
          ) : (
            <View
              className={`flex-row items-center justify-between gap-3 border-x border-black/5 bg-white px-4 py-2.5 ${
                item.first ? "rounded-t-2xl border-t" : "border-t"
              } ${item.last ? "rounded-b-2xl border-b" : ""}`}
            >
              <Text numberOfLines={1} className="min-w-0 flex-1 text-sm font-medium text-ink">
                {item.agent.name}
              </Text>
              <Text className="shrink-0 text-sm text-slate-500" style={{ fontVariant: ["tabular-nums"] }}>
                {formatNumber(item.agent.number)}
              </Text>
            </View>
          )
        }
        ListFooterComponent={
          <Pressable
            accessibilityRole="button"
            onPress={() => {
              setResetError(null);
              setConfirmReset(true);
            }}
            className="mt-6 flex-row items-center justify-center gap-2 rounded-2xl border border-dashed border-bk-400/60 px-4 py-3 active:bg-bk-50"
          >
            <ResetIcon />
            <Text className="text-sm font-semibold text-bk-600">Reset demo to fresh start</Text>
          </Pressable>
        }
      />

      {resume === "running" ? (
        <View className="absolute inset-0 items-center justify-center bg-surface/80">
          <ActivityIndicator size="large" color="#E2136E" accessibilityLabel="Opening your chat" />
        </View>
      ) : null}

      {confirmReset ? (
        <ConfirmDialog
          title="Reset the demo?"
          icon={<ResetIcon large color="#FFFFFF" />}
          body={
            <Text className="mt-2 text-center text-[13px] leading-relaxed text-slate-600">
              Every balance, transaction, and auto-approve setting goes back to the fresh start. Open chats are closed. No real
              money is involved.
            </Text>
          }
          cancelLabel="Keep as is"
          confirmLabel="Reset demo"
          busy={resetting}
          error={resetError}
          onCancel={() => setConfirmReset(false)}
          onConfirm={reset}
        />
      ) : null}

      <Splash hold={resume === "running"} />
    </View>
  );
}
