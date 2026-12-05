import { Fragment } from "react";
import { Text, View } from "react-native";
import type { Progress } from "@/lib/api/types";
import { actionInfo, actionLabel } from "../cards/action-info";
import { Appear } from "./Appear";

/**
 * "Send money · Receiver ✓ › Amount › Confirm" (design screens 05 to 07; mirrors web ProgressStepper):
 * done steps green, the current one pink, the rest grey. Each part is its own Text in a wrapping row,
 * so at 360 dp the steps move onto a second line instead of overflowing.
 */
export function ProgressStepper({ progress, delay = 0 }: { progress: Progress; delay?: number }) {
  const current = progress.steps.findIndex((s) => !s.done);
  const label = actionLabel(progress.action);
  const spoken = progress.steps.map((s, i) => `${s.label} ${s.done ? "done" : i === current ? "current" : "to do"}`).join(", ");
  const color = (i: number) => (progress.steps[i]!.done ? "text-emerald-600" : i === current ? "text-bk-500" : "text-slate-400");
  const icon = actionInfo(progress.action)?.icon;

  return (
    <Appear from="up" delay={delay} style={{ marginBottom: 8, marginLeft: 36, flexDirection: "row" }}>
      <View
        accessible
        accessibilityRole="text"
        accessibilityLabel={`${label} progress: ${spoken}`}
        className="max-w-full shrink flex-row flex-wrap items-center gap-x-1.5 gap-y-0.5 rounded-2xl border border-bk-100 bg-bk-50 px-2.5 py-1"
      >
        {icon ? <View style={{ transform: [{ scale: 0.75 }] }}>{icon}</View> : null}
        <Text className="text-[11px] font-semibold text-bk-600">{label} ·</Text>
        {progress.steps.map((s, i) => (
          <Fragment key={s.key}>
            {i > 0 ? <Text className={`text-[11px] font-semibold ${s.done ? "text-emerald-600" : i === current ? "text-bk-600" : "text-slate-400"}`}>›</Text> : null}
            <Text className={`text-[11px] font-semibold ${color(i)}`}>
              {s.label}
              {s.done ? " ✓" : ""}
            </Text>
          </Fragment>
        ))}
      </View>
    </Appear>
  );
}
