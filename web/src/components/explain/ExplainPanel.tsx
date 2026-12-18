import type { CandidateOut, DecideResponse } from '../../api/types'
import { money, pct } from '../../lib/format'

export function CandidateTable({ res }: { res: DecideResponse }) {
  const chosen = res.offer?.offer_id
  const rows = res.explanation.candidates
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Scrollable table">
      <table className="w-full min-w-[560px] text-left text-sm" data-testid="candidate-table">
        <caption className="sr-only">
          Every candidate offer with eligibility, probability, payout and expected value
        </caption>
        <thead className="text-xs uppercase tracking-wide opacity-90">
          <tr>
            <th scope="col" className="py-2 pr-3">
              Offer
            </th>
            <th scope="col" className="px-2">
              Eligible
            </th>
            <th scope="col" className="px-2 text-right">
              P(accept) ± σ
            </th>
            <th scope="col" className="px-2 text-right">
              Payout
            </th>
            <th scope="col" className="px-2 text-right">
              EV
            </th>
            <th scope="col" className="px-2 text-center">
              Floor
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-current/10">
          {rows.map((c) => (
            <CandidateRow key={c.offer_id} c={c} chosen={c.offer_id === chosen} />
          ))}
        </tbody>
      </table>
    </div>
  )
}

function CandidateRow({ c, chosen }: { c: CandidateOut; chosen: boolean }) {
  if (!c.eligible) {
    return (
      <tr className="opacity-90">
        <th scope="row" className="py-2 pr-3 font-normal">
          {c.title}
        </th>
        <td className="px-2" aria-label="not eligible">
          ✗
        </td>
        <td colSpan={4} className="px-2 text-[color:var(--bad)] italic">
          {c.filter_reason}
        </td>
      </tr>
    )
  }
  return (
    <tr
      className={chosen ? 'font-semibold' : 'font-normal'}
      style={
        chosen ? { background: 'color-mix(in srgb, var(--accent) 12%, transparent)' } : undefined
      }
      data-chosen={chosen}
    >
      <th scope="row" className="py-2 pr-3 text-left font-[inherit]">
        {chosen && (
          <span aria-label="chosen" className="mr-1 text-amber-500">
            ★
          </span>
        )}
        {c.title}
      </th>
      <td className="px-2" aria-label="eligible">
        ✓
      </td>
      <td className="px-2 text-right tnum">
        {pct(c.p ?? 0)} <span className="opacity-90">± {pct(c.std ?? 0)}</span>
      </td>
      <td className="px-2 text-right tnum">{money(c.payout)}</td>
      <td className="px-2 text-right tnum">{money(c.ev ?? 0)}</td>
      <td className="px-2 text-center" aria-label={c.passes_floor ? 'passes floor' : 'below floor'}>
        {c.passes_floor ? '✓' : <span className="text-[color:var(--bad)]">✗</span>}
      </td>
    </tr>
  )
}

export function ContributionBars({
  contributions,
}: {
  contributions: { feature: string; value: number }[]
}) {
  if (contributions.length === 0)
    return (
      <p className="text-sm opacity-90">
        This policy has no per-feature contributions (it is not a linear model).
      </p>
    )
  const max = Math.max(...contributions.map((c) => Math.abs(c.value)), 0.01)
  return (
    <ul className="space-y-1.5" aria-label="Top feature contributions to the log-odds">
      {contributions.map((c) => (
        <li
          key={c.feature}
          className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)_52px] items-center gap-2 text-sm"
        >
          <span className="truncate" title={c.feature}>
            {c.feature}
          </span>
          <span className="relative h-3 rounded bg-black/5" aria-hidden="true">
            <span className="absolute inset-y-0 left-1/2 w-px bg-black/30" />
            <span
              className="absolute inset-y-0 rounded"
              style={{
                width: `${(Math.abs(c.value) / max) * 50}%`,
                [c.value >= 0 ? 'left' : 'right']: '50%',
                background: c.value >= 0 ? 'var(--good)' : 'var(--bad)',
              }}
            />
          </span>
          <span
            className={`tnum text-right ${c.value >= 0 ? 'text-[color:var(--good)]' : 'text-[color:var(--bad)]'}`}
          >
            {c.value >= 0 ? '+' : ''}
            {c.value.toFixed(2)}
          </span>
        </li>
      ))}
    </ul>
  )
}

export function ExplainPanel({ res }: { res: DecideResponse }) {
  const ex = res.explanation
  return (
    <div className="space-y-5 p-5" data-testid="explain-panel">
      <div>
        <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide opacity-90">
          Signals used (first-party only)
        </h4>
        <ul className="flex flex-wrap gap-2">
          {ex.signals_used.map((s) => (
            <li key={s} className="rounded-full border border-current/20 px-2.5 py-0.5 text-xs">
              {s}
            </li>
          ))}
        </ul>
      </div>
      <div>
        <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide opacity-90">
          All candidates
        </h4>
        <CandidateTable res={res} />
        <p className="mt-2 text-xs opacity-90">
          EV = P(accept) × advertiser payout. An offer must also clear the{' '}
          {pct(ex.relevance_floor, 1)} relevance floor. σ is the model’s uncertainty about that
          probability.
        </p>
      </div>
      <div>
        <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide opacity-90">
          What pushed the chosen offer up or down
        </h4>
        <ContributionBars contributions={ex.contributions} />
      </div>
      <p
        className="border-t border-current/10 pt-3 text-xs opacity-90 tnum"
        data-testid="explain-meta"
      >
        <span className="rounded bg-black/10 px-1.5 py-0.5 font-semibold uppercase">{ex.mode}</span>{' '}
        {res.policy} · {res.policy_version} · {res.latency_ms.toFixed(1)} ms · propensity{' '}
        {res.propensity.toFixed(3)}
        {res.fallback_used && ' · timeout fallback used'}
      </p>
    </div>
  )
}
