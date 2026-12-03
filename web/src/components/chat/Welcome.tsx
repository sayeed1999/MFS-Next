import type { ReactNode } from "react";
import { firstName, greeting } from "@/lib/format";

const ARROW = (
  <svg viewBox="0 0 24 24" className="h-5 w-5 text-bk-500 transition group-hover:translate-x-1" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M5 12h14M13 6l6 6-6 6" />
  </svg>
);
const SPARK = "M12 2l2.2 6.3L20 10l-5.8 1.7L12 18l-2.2-6.3L4 10l5.8-1.7z";

const icon = (children: ReactNode) => (
  <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
);

// Top questions from design screen 02 / T-13.
const TOP = [
  {
    text: "What's my balance?",
    hint: "Instant, no PIN needed",
    tile: "from-bk-500 to-fuchsia-600 shadow-bk-500/30",
    icon: icon(<><rect x="3" y="6" width="18" height="13" rx="3" /><path d="M3 10h18M16 14.5h2" /></>),
  },
  {
    text: "Send money",
    hint: "You choose who and how much",
    tile: "from-fuchsia-500 to-violet-600 shadow-fuchsia-500/30",
    icon: icon(<><path d="M22 2L11 13" /><path d="M22 2l-7 20-4-9-9-4z" /></>),
  },
  {
    text: "Recharge my phone",
    hint: "Uses your own number",
    tile: "from-violet-500 to-indigo-600 shadow-violet-500/30",
    icon: icon(<><rect x="6" y="2" width="12" height="20" rx="3" /><path d="M11 18h2M12.5 7L10 11h4l-2.5 4" /></>),
  },
];
export const HELP_QUESTION = "What can you do?";

interface Props {
  name: string;
  disabled: boolean;
  onSend: (text: string) => void;
}

/** Design screen 02: shown while the conversation has no messages. */
export function Welcome({ name, disabled, onSend }: Props) {
  return (
    <main className="relative flex flex-1 flex-col overflow-y-auto px-5 pb-3 pt-7">
      <div className="pointer-events-none absolute left-1/2 top-4 h-64 w-64 -translate-x-1/2 rounded-full bg-bk-400/20 blur-3xl dark:bg-bk-500/20" />

      <div className="rise relative mx-auto h-24 w-24 shrink-0" style={{ animationDelay: ".05s" }}>
        <div className="breathe absolute -inset-3 rounded-full bg-gradient-to-br from-bk-400/50 to-violet-400/40 blur-xl" />
        <div className="orbit-fast absolute inset-0 rounded-full bg-[conic-gradient(from_0deg,#E2136E,#FF8FC0,#8B5CF6,#F2559A,#E2136E)] p-[3px]">
          <div className="h-full w-full rounded-full bg-[#FBF6F9] dark:bg-[#0F0B12]" />
        </div>
        <div className="float absolute inset-[9px] grid place-items-center rounded-full bg-gradient-to-br from-bk-500 to-fuchsia-700 text-white shadow-xl shadow-bk-500/40">
          <svg viewBox="0 0 24 24" className="h-9 w-9" fill="currentColor" aria-hidden="true">
            <path d={SPARK} />
            <path d="M19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9z" opacity=".75" />
          </svg>
        </div>
        <span className="twinkle absolute -right-2 top-1 h-2 w-2 rounded-full bg-bk-400" style={{ animationDelay: ".4s" }} />
        <span className="twinkle absolute -left-3 bottom-4 h-1.5 w-1.5 rounded-full bg-violet-400" style={{ animationDelay: "1.2s" }} />
      </div>

      <h1 className="rise relative mt-6 text-center text-[26px] font-bold leading-tight tracking-tight" style={{ animationDelay: ".15s" }}>
        {greeting()},{" "}
        <span className="bg-gradient-to-r from-bk-500 to-violet-500 bg-clip-text text-transparent">{firstName(name)}</span>
      </h1>
      <p className="rise relative mx-auto mt-2 max-w-[290px] text-center text-sm leading-relaxed text-slate-500 dark:text-slate-400" style={{ animationDelay: ".25s" }}>
        Just tell me what you need. I can check your balance, send money, cash out, or recharge a phone.
      </p>

      <div className="rise relative mt-7 flex items-center gap-2 px-1" style={{ animationDelay: ".35s" }}>
        <svg viewBox="0 0 24 24" className="h-3.5 w-3.5 text-bk-500" fill="currentColor" aria-hidden="true">
          <path d={SPARK} />
        </svg>
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">Top questions</h2>
      </div>

      <div className="relative mt-3 space-y-3">
        {TOP.map((q, i) => (
          <button
            key={q.text}
            type="button"
            disabled={disabled}
            onClick={() => onSend(q.text)}
            className="rise group block w-full rounded-2xl bg-gradient-to-r from-bk-500/50 via-fuchsia-400/40 to-violet-400/50 p-px text-left shadow-lg shadow-bk-500/10 transition duration-300 hover:-translate-y-1 hover:shadow-xl hover:shadow-bk-500/25 active:scale-[.98] disabled:opacity-60"
            style={{ animationDelay: `${0.5 + i * 0.15}s` }}
          >
            <span className="card-shine flex items-center gap-3 rounded-[15px] bg-white px-4 py-3.5 dark:bg-[#1A1320]">
              <span className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-gradient-to-br text-white shadow-md ${q.tile}`}>{q.icon}</span>
              <span className="min-w-0 flex-1">
                <span className="block text-[15px] font-semibold">{q.text}</span>
                <span className="block text-xs text-slate-500 dark:text-slate-400">{q.hint}</span>
              </span>
              {ARROW}
            </span>
          </button>
        ))}
      </div>

      <button
        type="button"
        disabled={disabled}
        onClick={() => onSend(HELP_QUESTION)}
        className="rise relative mx-auto mt-5 inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm font-medium text-bk-600 transition hover:bg-bk-50 disabled:opacity-60 dark:text-bk-200 dark:hover:bg-bk-500/10"
        style={{ animationDelay: ".95s" }}
      >
        <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
          <circle cx="12" cy="12" r="9" />
          <path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5v.2M12 17h.01" />
        </svg>
        {HELP_QUESTION}
      </button>
    </main>
  );
}
