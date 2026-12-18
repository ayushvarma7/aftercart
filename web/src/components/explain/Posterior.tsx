import type { CandidateOut } from '../../api/types'
import { pct } from '../../lib/format'

/** Mini posterior per top candidate: mean ± uncertainty, plus the value Thompson sampling drew. */
export function Posterior({ candidates, chosen }: { candidates: CandidateOut[]; chosen?: string }) {
  const top = candidates.filter((c) => c.eligible).slice(0, 5)
  if (top.length === 0) return <p className="text-sm opacity-90">No eligible candidates.</p>
  const xmax = Math.max(...top.map((c) => (c.p ?? 0) + 3 * (c.std ?? 0)), 0.02)
  const W = 300
  const H = 34
  const curve = (mu: number, sd: number) => {
    const s = Math.max(sd, 0.002)
    const pts: string[] = []
    let peak = 0
    const ys: number[] = []
    for (let i = 0; i <= 60; i++) {
      const xv = (i / 60) * xmax
      const y = Math.exp(-0.5 * ((xv - mu) / s) ** 2)
      ys.push(y)
      peak = Math.max(peak, y)
    }
    ys.forEach((y, i) => pts.push(`${(i / 60) * W},${H - (y / peak) * (H - 4)}`))
    return `M0,${H} L${pts.join(' L')} L${W},${H} Z`
  }
  return (
    <div data-testid="posterior">
      <ul className="space-y-2">
        {top.map((c) => {
          const px = (v: number) => (v / xmax) * W
          return (
            <li
              key={c.offer_id}
              className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)] items-center gap-3 text-sm"
            >
              <span className={c.offer_id === chosen ? 'font-semibold' : ''}>
                {c.offer_id === chosen && <span className="mr-1 text-amber-500">★</span>}
                {c.title}
                <span className="block text-xs opacity-80 tnum">
                  {pct(c.p ?? 0, 1)} ± {pct(c.std ?? 0, 1)}
                </span>
              </span>
              <svg
                viewBox={`0 0 ${W} ${H}`}
                className="w-full"
                role="img"
                aria-label={`Belief about acceptance for ${c.title}: ${pct(c.p ?? 0, 1)} plus or minus ${pct(c.std ?? 0, 1)}`}
              >
                <path d={curve(c.p ?? 0, c.std ?? 0)} fill="var(--accent, #6366f1)" opacity=".28" />
                <line
                  x1={px(c.p ?? 0)}
                  x2={px(c.p ?? 0)}
                  y1="2"
                  y2={H}
                  stroke="currentColor"
                  strokeWidth="1.5"
                />
                {c.p_sample != null && (
                  <g>
                    <line
                      x1={px(c.p_sample)}
                      x2={px(c.p_sample)}
                      y1="2"
                      y2={H}
                      stroke="#f59e0b"
                      strokeWidth="2"
                      strokeDasharray="3 2"
                    />
                    <circle cx={px(c.p_sample)} cy="5" r="3.5" fill="#f59e0b" />
                  </g>
                )}
              </svg>
            </li>
          )
        })}
      </ul>
      <p className="mt-3 text-xs opacity-90">
        The curve is what the model believes the acceptance rate is; the solid line is its mean. The
        amber dot is the single value drawn for this decision (Thompson sampling), which is how
        uncertain offers get a chance to prove themselves. Other policies have no sampled value.
      </p>
    </div>
  )
}
