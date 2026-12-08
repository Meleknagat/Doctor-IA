export function Mark({ className = 'size-8' }: { className?: string }) {
  // original mark: a horizon line crossing a half-disc — "a calm first look"
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden>
      <rect width="32" height="32" rx="9" fill="#145dff" />
      <path d="M8 19a8 8 0 0 1 16 0z" fill="#55d9ff" />
      <path d="M5.5 19h21" stroke="#ffffff" strokeWidth="1.4" strokeLinecap="round" />
      <circle cx="16" cy="24" r="1.3" fill="#ffffff" opacity=".8" />
    </svg>
  );
}

export function Logo({ compact, light }: { compact?: boolean; light?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2.5" aria-label="MEDVERSE">
      <Mark />
      {!compact && <span className={`font-display text-[1.3rem] tracking-[0.02em] ${light ? 'text-bone-50' : 'text-ink-900'}`}>Medverse</span>}
    </span>
  );
}
