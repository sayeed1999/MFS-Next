"use client";

import { useEffect, useState } from "react";

// Survives client-side navigation, so the splash plays once per page load (not on every "Switch").
let played = false;

export function Splash() {
  const [show] = useState(() => !played);
  useEffect(() => {
    played = true;
  }, []);
  if (!show) return null;
  return (
    <div
      className="splash absolute inset-0 z-50 flex flex-col items-center justify-center overflow-hidden bg-gradient-to-br from-bk-500 via-bk-600 to-[#4A0624] text-white"
      aria-hidden="true"
    >
      <div className="pointer-events-none absolute -left-20 -top-20 h-72 w-72 rounded-full bg-fuchsia-400/30 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-24 -right-16 h-72 w-72 rounded-full bg-violet-500/30 blur-3xl" />
      <div className="relative grid h-28 w-28 place-items-center">
        <span className="halo absolute inset-0 rounded-[34px] bg-white/30" />
        <svg viewBox="0 0 32 32" className="logo-in relative h-24 w-24 drop-shadow-2xl">
          <rect width="32" height="32" rx="9" fill="#fff" />
          <path className="draw" d="M8.5 22.5v-13l9 13v-13" fill="none" stroke="#E2136E" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
          <path className="draw" d="M21.5 11.5L26 16l-4.5 4.5" fill="none" stroke="#8B5CF6" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" style={{ animationDelay: "1s" }} />
        </svg>
      </div>
      <p className="tag-in relative mt-7 text-4xl font-extrabold tracking-tight" style={{ animationDelay: ".9s" }}>
        MFS Next
      </p>
      <p className="tag-in relative mt-2 text-sm font-medium uppercase tracking-[.25em] text-white/80" style={{ animationDelay: "1.15s" }}>
        Next-Generation MFS
      </p>
    </div>
  );
}
