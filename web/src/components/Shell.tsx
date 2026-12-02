import type { ReactNode } from "react";
import { Header } from "./Header";

export function Shell({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="screen bg-[#FBF6F9] text-slate-800 dark:bg-[#0F0B12] dark:text-slate-100">
      <Header />
      <main className="relative flex flex-1 flex-col overflow-y-auto px-5 pb-3 pt-7">
        <h1 className="text-xl font-bold tracking-tight">{title}</h1>
        {children}
      </main>
    </div>
  );
}
