export function AppLogo({ className = "h-6 w-6" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={`${className} shrink-0 drop-shadow`} aria-label="MFS Next logo" role="img">
      <rect width="32" height="32" rx="9" fill="#fff" />
      <path d="M8.5 22.5v-13l9 13v-13" fill="none" stroke="#E2136E" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M21.5 11.5L26 16l-4.5 4.5" fill="none" stroke="#8B5CF6" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
