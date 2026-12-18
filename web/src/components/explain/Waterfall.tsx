import { motion } from 'framer-motion'
import { pct } from '../../lib/format'

const logit = (p: number) => Math.log(Math.max(p, 1e-6) / Math.max(1 - p, 1e-6))

/** Waterfall of log-odds contributions that add up to the chosen offer's final P(accept). */
export function Waterfall({
  contributions,
  pAccept,
}: {
  contributions: { feature: string; value: number }[]
  pAccept: number
}) {
  if (contributions.length === 0)
    return (
      <p className="text-sm opacity-90">
        This policy has no per-feature contributions (it is not a linear model).
      </p>
    )
  const total = logit(pAccept)
  const listed = contributions.reduce((a, c) => a + c.value, 0)
  const rows = [
    ...contributions.map((c) => ({ label: c.feature, v: c.value })),
    { label: 'all other signals (incl. base rate)', v: total - listed },
  ]
  let cum = 0
  const bars = rows.map((r) => {
    const from = cum
    cum += r.v
    return { ...r, from, to: cum }
  })
  const lo = Math.min(0, ...bars.flatMap((b) => [b.from, b.to])) - 0.2
  const hi = Math.max(0, ...bars.flatMap((b) => [b.from, b.to])) + 0.2
  const x = (v: number) => ((v - lo) / (hi - lo)) * 100
  return (
    <div data-testid="waterfall">
      <ul className="space-y-1.5" aria-label="Log-odds waterfall for the chosen offer">
        {bars.map((b, i) => {
          const left = x(Math.min(b.from, b.to))
          const w = Math.abs(x(b.to) - x(b.from))
          return (
            <li
              key={b.label}
              className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_52px] items-center gap-2 text-sm"
            >
              <span className="truncate" title={b.label}>
                {b.label}
              </span>
              <span className="relative h-4 rounded bg-black/5 dark:bg-white/10" aria-hidden="true">
                <span
                  className="absolute inset-y-0 w-px bg-current opacity-40"
                  style={{ left: `${x(0)}%` }}
                />
                <motion.span
                  className="absolute inset-y-0.5 rounded"
                  style={{ background: b.v >= 0 ? 'var(--good)' : 'var(--bad)', left: `${left}%` }}
                  initial={{ width: 0 }}
                  animate={{ width: `${Math.max(w, 0.8)}%` }}
                  transition={{ delay: i * 0.05, duration: 0.3 }}
                />
              </span>
              <span
                className={`tnum text-right ${b.v >= 0 ? 'text-[color:var(--good)]' : 'text-[color:var(--bad)]'}`}
              >
                {b.v >= 0 ? '+' : ''}
                {b.v.toFixed(2)}
              </span>
            </li>
          )
        })}
      </ul>
      <p className="mt-3 border-t border-current/10 pt-2 text-sm">
        Log-odds {total.toFixed(2)} → P(accept) <strong className="tnum">{pct(pAccept, 1)}</strong>
      </p>
    </div>
  )
}
