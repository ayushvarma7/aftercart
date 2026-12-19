export function Logo({ className = '' }: { className?: string }) {
  return (
    <span
      className={`inline-flex items-center gap-2.5 font-display text-[1.125rem] font-extrabold tracking-[-0.02em] ${className}`}
    >
      <svg width="28" height="28" viewBox="0 0 32 32" aria-hidden="true">
        <rect width="32" height="32" rx="8" fill="#8f27d4" />
        <circle cx="16" cy="16" r="7" fill="none" stroke="#ffffff" strokeWidth="3" />
        <circle cx="16" cy="16" r="2.5" fill="#ffffff" />
      </svg>
      <span>
        Transaction<span className="text-brand"> Moment</span>
      </span>
    </span>
  )
}
