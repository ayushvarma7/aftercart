import { motion } from 'framer-motion'
import { cn } from '../../lib/cn'

const STAGES = [
  { key: 'eligibility', label: 'Eligibility', color: '#bf0000' },
  { key: 'features', label: 'Features', color: '#0ea5e9' },
  { key: 'scoring', label: 'Scoring', color: '#10b981' },
  { key: 'selection', label: 'Selection', color: '#f59e0b' },
] as const

/** Per-stage server timings of one decision against the latency budget (real numbers). */
export function LatencyBar({
  timings,
  budgetMs = 40,
  animate = true,
  className,
}: {
  timings: Record<string, number>
  budgetMs?: number
  animate?: boolean
  className?: string
}) {
  const total = STAGES.reduce((a, s) => a + (timings[s.key] ?? 0), 0)
  const scale = Math.max(budgetMs, total * 1.1)
  let acc = 0
  return (
    <div className={cn('text-left', className)} data-testid="latency-bar">
      <div
        className="relative h-3 overflow-hidden rounded-full bg-black/10 dark:bg-white/10"
        role="img"
        aria-label={`Decision took ${total.toFixed(1)} milliseconds of a ${budgetMs} millisecond budget`}
      >
        {STAGES.map((s, i) => {
          const v = timings[s.key] ?? 0
          const left = (acc / scale) * 100
          acc += v
          return (
            <motion.span
              key={s.key}
              className="absolute inset-y-0 block"
              style={{ left: `${left}%`, background: s.color, minWidth: v > 0 ? 3 : 0 }}
              initial={animate ? { width: 0 } : false}
              animate={{ width: `${(v / scale) * 100}%` }}
              transition={{ delay: animate ? 0.15 * i : 0, duration: 0.35, ease: 'easeOut' }}
            />
          )
        })}
      </div>
      <ul className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-xs sm:grid-cols-4">
        {STAGES.map((s) => (
          <li key={s.key} className="flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className="h-2 w-2 rounded-full"
              style={{ background: s.color }}
            />
            <span>{s.label}</span>
            <span className="ml-auto tabular-nums font-semibold">
              {(timings[s.key] ?? 0).toFixed(2)} ms
            </span>
          </li>
        ))}
      </ul>
      <p className="mt-1.5 text-xs opacity-80">
        Total {total.toFixed(2)} ms against a {budgetMs} ms budget. After that the checkout falls
        back to a safe default rather than make the shopper wait.
      </p>
    </div>
  )
}
