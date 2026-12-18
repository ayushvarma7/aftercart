import { motion } from 'framer-motion'
import { useQuery } from '@tanstack/react-query'
import { api } from '../../api/client'
import type { DecideRequest, Diff, OfferStat } from '../../api/types'
import { pct } from '../../lib/format'

function Bar({ label, before, after }: { label: string; before: number; after: number }) {
  const scale = Math.max(1, Math.abs(before), Math.abs(after))
  const w = (v: number) => `${(Math.abs(v) / scale) * 50}%`
  const side = (v: number) => (v >= 0 ? { left: '50%' } : { right: '50%' })
  return (
    <div className="grid grid-cols-[110px_1fr_120px] items-center gap-3 text-sm">
      <span className="truncate">{label}</span>
      <span className="relative h-5 rounded bg-black/5 dark:bg-white/10" aria-hidden="true">
        <span className="absolute inset-y-0 left-1/2 w-px bg-current opacity-30" />
        <span
          className="absolute top-0 h-2.5 rounded bg-slate-400/70"
          style={{ width: w(before), ...side(before) }}
        />
        <motion.span
          className="absolute bottom-0 h-2.5 rounded"
          style={{ background: after >= before ? 'var(--good)' : 'var(--bad)', ...side(after) }}
          initial={{ width: w(before) }}
          animate={{ width: w(after) }}
          transition={{ duration: 0.8, ease: 'easeOut' }}
        />
      </span>
      <span className="tnum text-right">
        {before.toFixed(2)} → <strong>{after.toFixed(2)}</strong>
      </span>
    </div>
  )
}

/** The global model's belief about this context before and after the response. */
function PosteriorShift({ g }: { g: Diff['global'] }) {
  const W = 320
  const H = 56
  const xmax = Math.max(g.mean_before + 3 * g.std_before, g.mean_after + 3 * g.std_after, 0.02)
  const path = (mu: number, sd: number) => {
    const s = Math.max(sd, 0.002)
    const ys = Array.from({ length: 81 }, (_, i) =>
      Math.exp(-0.5 * (((i / 80) * xmax - mu) / s) ** 2),
    )
    const peak = Math.max(...ys)
    return `M0,${H} L${ys.map((y, i) => `${(i / 80) * W},${H - (y / peak) * (H - 6)}`).join(' L')} L${W},${H} Z`
  }
  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="mt-2 w-full max-w-md"
      role="img"
      aria-label="Belief about acceptance before and after"
    >
      <path d={path(g.mean_before, g.std_before)} fill="#94a3b8" opacity=".45" />
      <motion.path
        d={path(g.mean_after, g.std_after)}
        fill="var(--accent, #6366f1)"
        opacity=".5"
        initial={{ opacity: 0 }}
        animate={{ opacity: 0.55 }}
        transition={{ duration: 0.8 }}
      />
    </svg>
  )
}

/** "Next 5 orders": five dry runs of this same order against the just-updated model. */
function Forecast({ req, title }: { req: DecideRequest; title: (id: string) => string }) {
  const q = useQuery({
    queryKey: [
      'forecast',
      req.shopper_id,
      req.retailer_id,
      JSON.stringify(req.items),
      req.client_time,
    ],
    queryFn: async () => {
      const rs = await Promise.all(Array.from({ length: 5 }, () => api.whatif(req)))
      const tally = new Map<string, number>()
      for (const r of rs) {
        const k = r.offer?.offer_id ?? 'none'
        tally.set(k, (tally.get(k) ?? 0) + 1)
      }
      return [...tally.entries()].sort((a, b) => b[1] - a[1])
    },
    staleTime: Infinity,
  })
  return (
    <div data-testid="forecast">
      <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide opacity-90">
        Next 5 orders like this one
      </h4>
      {q.isPending ? (
        <p className="text-sm opacity-80">Simulating…</p>
      ) : (
        <ul className="space-y-1 text-sm">
          {(q.data ?? []).map(([id, n]) => (
            <li key={id} className="flex items-center gap-2">
              <span className="w-40 truncate sm:w-56">
                {id === 'none' ? 'Show nothing' : title(id)}
              </span>
              <span className="flex gap-1" aria-label={`${n} of 5`}>
                {Array.from({ length: n }, (_, i) => (
                  <motion.span
                    key={i}
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    transition={{ delay: i * 0.08 }}
                    className="h-3 w-3 rounded-sm"
                    style={{ background: 'var(--accent, #6366f1)' }}
                  />
                ))}
              </span>
              <span className="tnum opacity-80">{n}/5</span>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-1 text-xs opacity-80">
        Five dry runs against the model as it is now (the choice is partly random while the model is
        still unsure). Nothing is recorded.
      </p>
    </div>
  )
}

export function LearnDiff({
  diff,
  offers,
  req,
}: {
  diff: Diff
  offers: OfferStat[]
  req?: DecideRequest
}) {
  const title = (id: string) => offers.find((o) => o.offer_id === id)?.title ?? id
  const before = new Map(diff.ranking_before.map((r, i) => [r.offer_id, i]))
  const verb =
    diff.outcome === 'accept'
      ? 'accepted'
      : diff.outcome === 'dismiss'
        ? 'marked not relevant'
        : 'declined'
  const g = diff.global
  return (
    <section
      aria-label="Watch it learn"
      data-testid="learn-diff"
      className="rise rounded-2xl p-5 shadow-sm ring-1 ring-black/10"
      style={{ background: 'var(--surface)' }}
    >
      <h3 className="text-lg font-bold">
        Watch it learn{' '}
        <span className="ml-1 text-sm font-normal opacity-90">
          You {verb} “{title(diff.offer_id)}”
        </span>
      </h3>
      <div className="mt-4 space-y-5">
        <div>
          <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide opacity-90">For you</h4>
          <Bar label="This offer" before={diff.shopper.before} after={diff.shopper.after} />
          {Object.entries(diff.shopper.tags).map(([t, v]) => (
            <div key={t} className="mt-1.5">
              <Bar label={`tag: ${t}`} before={0} after={v} />
            </div>
          ))}
          {diff.shopper.capped && (
            <p className="mt-2 text-sm opacity-90" data-testid="capped-note">
              This offer is now capped for you (already accepted, or shown too often this week).
            </p>
          )}
        </div>
        <div>
          <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide opacity-90">
            For everyone like you
          </h4>
          <p className="tnum text-sm" data-testid="global-diff">
            P(accept) for this context: {pct(g.mean_before, 2)} →{' '}
            <strong>{pct(g.mean_after, 2)}</strong>{' '}
            <span className="opacity-90">
              (uncertainty ±{pct(g.std_before, 2)} → ±{pct(g.std_after, 2)})
            </span>
          </p>
          <PosteriorShift g={g} />
          <p className="mt-1 text-xs opacity-90">
            Grey: belief before. Colour: belief after. The shared model moves a little per response;
            the per-shopper layer moves right away.
          </p>
        </div>
        {req && <Forecast req={req} title={title} />}
        <div>
          <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide opacity-90">
            Your next order here would rank
          </h4>
          <ol className="space-y-1 text-sm" data-testid="next-ranking">
            {diff.next_ranking_preview.map((r, i) => {
              const prev = before.get(r.offer_id)
              const arrow = prev === undefined ? 'new' : prev > i ? '↑' : prev < i ? '↓' : '·'
              return (
                <li key={r.offer_id} className="flex items-center gap-2">
                  <span className="w-5 text-right opacity-90 tnum">{i + 1}</span>
                  <span
                    className={
                      arrow === '↑'
                        ? 'text-[color:var(--good)]'
                        : arrow === '↓'
                          ? 'text-[color:var(--bad)]'
                          : 'opacity-90'
                    }
                    aria-label={`rank change ${arrow}`}
                  >
                    {arrow}
                  </span>
                  <span>{title(r.offer_id)}</span>
                  <span className="ml-auto opacity-90 tnum">{pct(r.p, 1)}</span>
                </li>
              )
            })}
          </ol>
        </div>
      </div>
    </section>
  )
}
