export function Logo({ className = '' }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 font-semibold tracking-tight ${className}`}>
      <svg width="26" height="26" viewBox="0 0 32 32" aria-hidden="true">
        <rect width="32" height="32" rx="8" fill="#111827" stroke="#fbbf24" strokeOpacity=".4" />
        <circle cx="16" cy="16" r="7" fill="none" stroke="#fbbf24" strokeWidth="3" />
        <circle cx="16" cy="16" r="2.5" fill="#fbbf24" />
      </svg>
      <span>
        Transaction<span className="text-amber-300"> Moment</span>
      </span>
    </span>
  )
}
