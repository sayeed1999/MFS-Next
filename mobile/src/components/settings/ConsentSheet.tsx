import { Text, View } from "react-native";
import { ConfirmDialog } from "../ConfirmDialog";
import { ZapIcon } from "../icons";
import { ACTIONS, type ActionInfo } from "./actions";

interface Props {
  action: ActionInfo;
  busy: boolean;
  error: string | null;
  onNotNow: () => void;
  onAgree: () => void;
}

function Point({ children }: { children: string }) {
  return (
    <View className="flex-row gap-2">
      <Text className="text-[12.5px] text-emerald-600">✓</Text>
      <Text className="min-w-0 flex-1 text-[12.5px] text-ink">{children}</Text>
    </View>
  );
}

/** Design screen 17: explicit consent before auto-approve is turned on (R-10). Android back = "Not now". */
export function ConsentSheet({ action, busy, error, onNotNow, onAgree }: Props) {
  const others = ACTIONS.filter((a) => a.key !== action.key).map((a) => a.label);
  const othersText = `${others[0]} and ${others[1]!.toLowerCase()}`;
  return (
    <ConfirmDialog
      title={`Turn on auto-approve for ${action.label}?`}
      icon={<ZapIcon large />}
      body={
        <>
          <Text className="mt-2 text-center text-[13px] leading-relaxed text-slate-600">
            Direct commands with every detail, like <Text className="font-bold text-bk-600">“{action.example}”</Text>, will run{" "}
            <Text className="font-bold">without asking you to confirm</Text>.
          </Text>
          <View className="mt-4 gap-2 rounded-2xl bg-slate-50 p-3">
            <Point>Your PIN is still asked every time.</Point>
            <Point>Requests and incomplete commands still ask to confirm.</Point>
            <Point>{`Only ${action.label}. ${othersText} stay as they are.`}</Point>
          </View>
        </>
      }
      cancelLabel="Not now"
      confirmLabel="I agree, turn on"
      busy={busy}
      error={error}
      onCancel={onNotNow}
      onConfirm={onAgree}
    />
  );
}
