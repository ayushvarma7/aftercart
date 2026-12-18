import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api/client'
import type { ExperimentsReport, OpeReport, ResultsReport } from '../api/types'
import { LineCard } from '../components/charts/LineCard'
import { colorFor } from '../components/charts/colors'
import { Drift } from '../components/insights/Drift'
import { Switches } from '../components/insights/Switches'
import { CrowdPanel } from '../components/insights/CrowdPanel'
import { money, num, pct, titleCase } from '../lib/format'
import { useMetricsStream } from '../lib/useMetricsStream'

function Tile({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div
      className="rounded-2xl bg-surface p-4 shadow-sm ring-1 ring-line"
      data-testid={`kpi-${label.toLowerCase().replace(/\W+/g, '-')}`}
    >
      <div className="text-xs uppercase tracking-wide text-muted">{label}</div>
      <div className="mt-1 text-2xl font-semibold tnum">{value}</div>
      {hint && <div className="mt-0.5 text-xs text-muted">{hint}</div>}
    </div>
  )
}

function Missing({ what, cmd }: { what: string; cmd: string }) {
  return (
    <p className="text-sm text-muted">
      {what} has not been generated yet. Run{' '}
      <code className="rounded bg-sunken px-1.5 py-0.5 text-ink">{cmd}</code>.
    </p>
  )
}

export function Insights() {
  const { latest: s, history, status } = useMetricsStream(600)
  const policies = useQuery({
    queryKey: ['policy-table'],
    queryFn: api.policyTable,
    refetchInterval: 3000,
  })
  const curves = useQuery({
    queryKey: ['curves'],
    queryFn: () => api.curves(100),
    refetchInterval: 3000,
  })
  const segments = useQuery({
    queryKey: ['segments'],
    queryFn: api.segments,
    refetchInterval: 5000,
  })
  const events = useQuery({ queryKey: ['events'], queryFn: api.events, refetchInterval: 4000 })
  const offers = useQuery({ queryKey: ['offers'], queryFn: api.offers, refetchInterval: 5000 })
  const results = useQuery({
    queryKey: ['rep', 'results'],
    queryFn: () => api.report<ResultsReport>('results'),
    retry: false,
  })
  const exps = useQuery({
    queryKey: ['rep', 'experiments'],
    queryFn: () => api.report<ExperimentsReport>('experiments'),
    retry: false,
  })
  const ope = useQuery({
    queryKey: ['rep', 'ope'],
    queryFn: () => api.report<OpeReport>('ope'),
    retry: false,
  })
  const [segDim, setSegDim] = useState('device')

  const mix = Object.entries(s?.offer_mix ?? {})
    .map(([id, n]) => ({ name: offers.data?.find((o) => o.offer_id === id)?.title ?? id, n }))
    .sort((a, b) => b.n - a.n)
    .slice(0, 12)
  const liveCurves = Object.fromEntries(
    Object.entries(curves.data?.series ?? {}).map(([p, c]) => [p, { x: c.x, y: c.rpt }]),
  )
  const liveRegret = Object.fromEntries(
    Object.entries(curves.data?.series ?? {}).map(([p, c]) => [p, { x: c.x, y: c.cum_regret }]),
  )
  const liveExplore = Object.fromEntries(
    Object.entries(curves.data?.series ?? {}).map(([p, c]) => [p, { x: c.x, y: c.explore }]),
  )
  const markers = (events.data ?? []).map((e) => ({
    x: Number((e.payload as { after_decisions?: number }).after_decisions ?? 0),
    label:
      e.kind === 'drift'
        ? `drift → ${String((e.payload as { rule_version?: string }).rule_version)}`
        : 'new offer',
  }))
  const lat = history.map((h, i) => ({
    x: i,
    p50: h.p50_ms ?? 0,
    p95: h.p95_ms ?? 0,
    p99: h.p99_ms ?? 0,
  }))
  const offLearn = exps.data?.learning.series ?? {}
  const seg = segments.data?.[segDim] ?? []

  return (
    <div className="mx-auto max-w-6xl space-y-8 px-4 py-8 sm:px-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold">Insights</h1>
          <p className="text-muted">
            Live metrics from the decision log (last 10 minutes), plus offline experiment results.
          </p>
        </div>
        <span
          className={`inline-block min-w-36 rounded-full px-3 py-1 text-center text-xs font-semibold ${status === 'live' ? 'bg-green-100 text-green-800' : status === 'reconnecting' ? 'bg-amber-100 text-amber-900' : 'bg-line text-muted'}`}
          role="status"
          data-testid="stream-status"
        >
          {status === 'live'
            ? '● live (SSE)'
            : status === 'reconnecting'
              ? '↻ reconnecting…'
              : '○ connecting…'}
        </span>
      </header>

      <section
        aria-label="Key metrics"
        className="grid grid-cols-2 gap-3 md:grid-cols-4 lg:grid-cols-6"
      >
        <Tile
          label="Accept rate"
          value={s?.accept_rate != null ? pct(s.accept_rate) : '–'}
          hint={`${num(s?.n_decisions ?? 0)} decisions`}
        />
        <Tile label="Revenue / checkout" value={s?.rpt != null ? money(s.rpt) : '–'} />
        <Tile
          label="Retailer revenue"
          value={s?.retailer_revenue_pt != null ? money(s.retailer_revenue_pt) : '–'}
          hint="per checkout"
        />
        <Tile
          label="Platform revenue"
          value={s?.platform_revenue_pt != null ? money(s.platform_revenue_pt) : '–'}
          hint="per checkout"
        />
        <Tile
          label="Dismiss rate"
          value={s?.dismiss_rate != null ? pct(s.dismiss_rate) : '–'}
          hint={`explore share ${s?.explore_share != null ? pct(s.explore_share, 0) : '–'}`}
        />
        <Tile
          label="p95 latency"
          value={s?.p95_ms != null ? `${s.p95_ms.toFixed(1)} ms` : '–'}
          hint={`p50 ${s?.p50_ms?.toFixed(1) ?? '–'} · p99 ${s?.p99_ms?.toFixed(1) ?? '–'}`}
        />
      </section>

      <Switches />
      <Drift />

      <CrowdPanel />

      <section
        aria-label="Live policy comparison"
        className="rounded-2xl bg-surface p-4 shadow-sm ring-1 ring-line"
      >
        <h2 className="font-semibold">Policy comparison (live crowd runs)</h2>
        <p className="mb-3 text-xs text-muted">
          Each row is every crowd decision served by that policy since the last reset. CIs are
          normal approximations. The shared model keeps learning, so order of runs matters; the
          offline table below uses identical replayed traffic.
        </p>
        {(policies.data ?? []).length === 0 ? (
          <p className="text-sm text-muted">Run a crowd above to populate this table.</p>
        ) : (
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Scrollable table">
            <table className="w-full min-w-[520px] text-sm" data-testid="live-policy-table">
              <thead className="text-left text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th className="py-1">Policy</th>
                  <th className="text-right">n</th>
                  <th className="text-right">Accept rate</th>
                  <th className="text-right">RPT (95% CI)</th>
                  <th className="text-right">Lift vs random</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {policies.data?.map((p) => (
                  <tr key={p.policy}>
                    <td className="py-1.5">
                      <span
                        className="mr-2 inline-block h-2.5 w-2.5 rounded-full"
                        style={{ background: colorFor(p.policy) }}
                      />
                      {p.policy}
                    </td>
                    <td className="text-right tnum">{num(p.n)}</td>
                    <td className="text-right tnum">{pct(p.accept_rate)}</td>
                    <td className="text-right tnum">
                      {money(p.rpt)}{' '}
                      <span className="text-muted">
                        ({money(p.rpt_lo)} to {money(p.rpt_hi)})
                      </span>
                    </td>
                    <td className="text-right tnum">
                      {p.lift_vs_random == null
                        ? 'n/a'
                        : `${p.lift_vs_random >= 0 ? '+' : ''}${(p.lift_vs_random * 100).toFixed(0)}%`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <LineCard
          title="Live rolling RPT by policy"
          subtitle="Revenue per checkout, per 100 crowd decisions"
          series={liveCurves}
          xLabel="crowd decisions"
          yFormat={(v) => `$${v.toFixed(2)}`}
          refLines={markers}
          empty="Run a crowd to see the learning curve."
        />
        <LineCard
          title="Live cumulative regret"
          subtitle="Oracle expected revenue minus chosen expected revenue (simulation truth)"
          series={liveRegret}
          xLabel="crowd decisions"
          yFormat={(v) => v.toFixed(0)}
          refLines={markers}
          empty="Run a crowd to see regret."
        />
        <LineCard
          title="Explore share"
          subtitle="Share of decisions where the chosen offer was not the top expected value"
          series={liveExplore}
          xLabel="crowd decisions"
          yFormat={(v) => pct(v, 0)}
          empty="No decisions yet."
        />
        <section className="rounded-2xl bg-surface p-4 shadow-sm ring-1 ring-line">
          <h3 className="font-semibold">Offer mix (last 10 min)</h3>
          {mix.length === 0 ? (
            <p className="py-16 text-center text-sm text-muted">No offers shown yet.</p>
          ) : (
            <div className="h-72" role="img" aria-label="Offer mix bar chart">
              <ResponsiveContainer>
                <BarChart data={mix} layout="vertical" margin={{ left: 60, right: 12 }}>
                  <CartesianGrid horizontal={false} strokeOpacity={0.25} />
                  <XAxis type="number" fontSize={11} />
                  <YAxis type="category" dataKey="name" width={150} fontSize={11} />
                  <Tooltip />
                  <Bar dataKey="n" fill="#bf0000" radius={3} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>
        <LineCard
          title="Decision latency (SSE ticks)"
          subtitle="Engine compute time per decision, rolling 10-minute window"
          series={{
            p50: { x: lat.map((l) => l.x), y: lat.map((l) => l.p50) },
            p95: { x: lat.map((l) => l.x), y: lat.map((l) => l.p95) },
            p99: { x: lat.map((l) => l.x), y: lat.map((l) => l.p99) },
          }}
          xLabel="seconds"
          yFormat={(v) => `${v.toFixed(1)}ms`}
          height={220}
        />
        <section className="rounded-2xl bg-surface p-4 shadow-sm ring-1 ring-line">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold">Segment breakdown</h3>
            <div role="group" aria-label="Segment dimension" className="flex gap-1">
              {['device', 'vertical', 'segment', 'time'].map((d) => (
                <button
                  key={d}
                  type="button"
                  aria-pressed={segDim === d}
                  onClick={() => setSegDim(d)}
                  className={`rounded-full px-2.5 py-0.5 text-xs ${segDim === d ? 'bg-slate-900 text-white' : 'bg-sunken'}`}
                >
                  {d}
                </button>
              ))}
            </div>
          </div>
          {seg.length === 0 ? (
            <p className="py-16 text-center text-sm text-muted">No crowd data yet.</p>
          ) : (
            <table className="mt-3 w-full text-sm" data-testid="segment-table">
              <thead className="text-left text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th>{titleCase(segDim)}</th>
                  <th className="text-right">n</th>
                  <th className="text-right">Accept</th>
                  <th className="text-right">RPT</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {seg.map((r) => (
                  <tr key={r.key}>
                    <td className="py-1">{titleCase(r.key)}</td>
                    <td className="text-right tnum">{num(r.n)}</td>
                    <td className="text-right tnum">{pct(r.accept_rate)}</td>
                    <td className="text-right tnum">{money(r.rpt)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>

      <section aria-label="Offline experiments" className="space-y-6">
        <h2 className="text-2xl font-bold">Offline experiments</h2>
        <div className="rounded-2xl bg-surface p-4 shadow-sm ring-1 ring-line">
          <h3 className="font-semibold">Policy lift on identical replayed traffic</h3>
          {results.data ? (
            <>
              <p className="mb-3 text-xs text-muted">
                Command:{' '}
                <code>
                  run_comparison.py --n {results.data.args.n} --offset {results.data.args.offset}{' '}
                  --seed {results.data.args.seed}
                </code>
                . 95% bootstrap CIs; lift is paired against random.
              </p>
              <div
                className="overflow-x-auto"
                tabIndex={0}
                role="region"
                aria-label="Scrollable table"
              >
                <table className="w-full min-w-[640px] text-sm" data-testid="offline-results">
                  <thead className="text-left text-xs uppercase tracking-wide text-muted">
                    <tr>
                      <th>Policy</th>
                      <th className="text-right">Accept rate</th>
                      <th className="text-right">RPT (95% CI)</th>
                      <th className="text-right">Lift vs random</th>
                      <th className="text-right">Regret</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {Object.entries(results.data.results).map(([p, r]) => (
                      <tr key={p}>
                        <td className="py-1.5">
                          <span
                            className="mr-2 inline-block h-2.5 w-2.5 rounded-full"
                            style={{ background: colorFor(p) }}
                          />
                          {p}
                        </td>
                        <td className="text-right tnum">{pct(r.accept_ci[0])}</td>
                        <td className="text-right tnum">
                          {money(r.rpt_ci[0])}{' '}
                          <span className="text-muted">
                            ({money(r.rpt_ci[1])} to {money(r.rpt_ci[2])})
                          </span>
                        </td>
                        <td className="text-right tnum">
                          {p === 'random'
                            ? 'baseline'
                            : r.lift_vs_random
                              ? `${(r.lift_vs_random[0] * 100).toFixed(0)}% (${(r.lift_vs_random[1] * 100).toFixed(0)} to ${(r.lift_vs_random[2] * 100).toFixed(0)})`
                              : 'n/a'}
                        </td>
                        <td className="text-right tnum">{r.mean_regret.toFixed(3)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : (
            <Missing what="The comparison" cmd="make experiments" />
          )}
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <LineCard
            title="Learning curve (offline)"
            subtitle="Rolling RPT per 2,000 checkouts"
            series={Object.fromEntries(
              Object.entries(offLearn).map(([p, c]) => [p, { x: c.x, y: c.rpt }]),
            )}
            xLabel="checkouts"
            yFormat={(v) => `$${v.toFixed(2)}`}
            empty={<Missing what="The learning curve" cmd="make experiments" />}
          />
          <LineCard
            title="Cumulative regret (offline)"
            subtitle="Lower is better. Regret uses the hidden rule's true probabilities."
            series={Object.fromEntries(
              Object.entries(offLearn).map(([p, c]) => [p, { x: c.x, y: c.cum_regret }]),
            )}
            xLabel="checkouts"
            yFormat={(v) => v.toFixed(0)}
            empty={<Missing what="Regret" cmd="make experiments" />}
          />
          <LineCard
            title="Cold start: rank of a newly launched offer"
            subtitle="Mean rank of the new offer by policy vs its true rank (1 = best). Windows of 100 eligible checkouts."
            series={Object.fromEntries([
              ...(exps.data?.cold ?? []).map(
                (c) => [c.policy, { x: c.opportunities, y: c.policy_mean_rank }] as const,
              ),
              ...(exps.data?.cold[0]
                ? [
                    [
                      'random',
                      { x: exps.data.cold[0].opportunities, y: exps.data.cold[0].oracle_mean_rank },
                    ] as const,
                  ]
                : []),
            ])}
            xLabel="eligible checkouts after launch"
            yFormat={(v) => v.toFixed(1)}
            empty={<Missing what="Cold start" cmd="make experiments" />}
            note={
              exps.data ? (
                <>
                  Grey line is the true rank. Opportunities to reach the correct rank:{' '}
                  {exps.data.cold
                    .map((c) => `${c.policy} ${c.impressions_to_correct_rank ?? 'not reached'}`)
                    .join(' · ')}
                  .
                </>
              ) : undefined
            }
          />
          <LineCard
            title="Drift recovery (rule_v1 → rule_v2)"
            subtitle="Efficiency = realised ÷ oracle expected revenue per 1,000 checkouts"
            series={Object.fromEntries(
              Object.entries(exps.data?.drift.series ?? {}).map(([p, d]) => [
                p,
                { x: d.x, y: d.efficiency },
              ]),
            )}
            refLines={exps.data ? [{ x: exps.data.drift.switch_at, label: 'drift' }] : []}
            xLabel="checkouts"
            yFormat={(v) => pct(v, 0)}
            empty={<Missing what="Drift" cmd="make experiments" />}
            note={
              exps.data ? (
                <>
                  Recovery (checkouts until back within 95% of pre-drift):{' '}
                  {Object.entries(exps.data.drift.series)
                    .map(([p, d]) => `${p} ${d.recovery_decisions ?? 'not within horizon'}`)
                    .join(' · ')}
                  .
                </>
              ) : undefined
            }
          />
        </div>

        <div
          className="rounded-2xl bg-surface p-4 shadow-sm ring-1 ring-line"
          data-testid="ope-panel"
        >
          <h3 className="font-semibold">Off-policy evaluation: estimate vs truth</h3>
          {ope.data ? (
            <>
              <p className="mb-3 text-xs text-muted">
                Logged from a uniform-random behavior policy with recorded propensities; targets are
                the logistic and popularity policies. Truth is from the hidden rule.
              </p>
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-muted">
                  <tr>
                    <th>Estimator</th>
                    <th className="text-right">Estimate (95% CI)</th>
                    <th className="text-right">Truth</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {Object.entries(ope.data.synthetic.estimates).flatMap(([target, ests]) =>
                    Object.entries(ests).map(([name, e]) => (
                      <tr key={`${target}-${name}`}>
                        <td className="py-1.5">
                          {name.toUpperCase()} <span className="text-muted">({target})</span>
                        </td>
                        <td className="text-right tnum">
                          {money(e.mean, 3)}{' '}
                          <span className="text-muted">
                            ({money(e.lo, 3)} to {money(e.hi, 3)})
                          </span>
                        </td>
                        <td className="text-right tnum">
                          {money(ope.data.synthetic.truth[target] ?? 0, 3)}
                        </td>
                      </tr>
                    )),
                  )}
                </tbody>
              </table>
            </>
          ) : (
            <Missing what="OPE" cmd="make ope" />
          )}
        </div>
      </section>
    </div>
  )
}
