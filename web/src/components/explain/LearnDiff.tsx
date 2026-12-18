import type { Diff, OfferStat } from '../../api/types'
import { pct } from '../../lib/format'

function Bar({ label, before, after }: { label: string; before: number; after: number }) {
  const scale = Math.max(1, Math.abs(before), Math.abs(after))
  const w = (v: number) => `${(Math.abs(v) / scale) * 50}%`
  const side = (v: number) => (v >= 0 ? { left: '50%' } : { right: '50%' })
  return (
    <div className="grid grid-cols-[110px_1fr_120px] items-center gap-3 text-sm">
      <span className="truncate">{label}</span>
      <span className="relative h-5 rounded bg-black/5" aria-hidden="true">
        <span className="absolute inset-y-0 left-1/2 w-px bg-black/30" />
        <span
          className="absolute top-0 h-2.5 rounded bg-slate-400/70"
          style={{ width: w(before), ...side(before) }}
        />
        <span
          className="absolute bottom-0 h-2.5 rounded"
          style={{
            width: w(after),
            background: after >= before ? 'var(--good)' : 'var(--bad)',
            ...side(after),
          }}
        />
      </span>
      <span className="tnum text-right">
        {before.toFixed(2)} → <strong>{after.toFixed(2)}</strong>
      </span>
    </div>
  )
}

export function LearnDiff({ diff, offers }: { diff: Diff; offers: OfferStat[] }) {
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
          <p className="mt-1 text-xs opacity-90">
            The shared model moves a little per response; the per-shopper layer moves right away.
          </p>
        </div>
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
