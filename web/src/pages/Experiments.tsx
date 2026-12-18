import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../api/client'
import { Badge, Card, Skeleton } from '../components/ui'

interface Look {
  n: number
  control_rpt: number
  treatment_rpt: number
  uplift: number
  lo: number | null
  hi: number | null
  p: number
  verdict: string
}
interface Guardrail {
  key: string
  label: string
  control: number
  treatment: number
  limit: string
  ok: boolean
}
interface Run {
  seed: number
  verdict: string
  reason: string
  stopped_at: number
  looks: Look[]
  guardrails: Guardrail[]
}
interface AbReport {
  n_max: number
  seeds: number[]
  scenarios: Record<string, Run[]>
}

const VERDICT: Record<string, { label: string; tone: 'good' | 'warn' | 'bad' | 'neutral' }> = {
  ship: { label: 'Ship', tone: 'good' },
  do_not_ship: { label: "Don't ship", tone: 'bad' },
  no_effect: { label: 'No effect found', tone: 'neutral' },
  keep_running: { label: 'Keep running', tone: 'warn' },
}

function verdictBadge(v: string) {
  const d = VERDICT[v] ?? { label: v, tone: 'neutral' as const }
  return <Badge tone={d.tone}>{d.label}</Badge>
}

export function Experiments() {
  const q = useQuery({
    queryKey: ['abtest'],
    queryFn: () => api.report<AbReport>('abtest'),
    retry: 0,
  })
  const names = Object.keys(q.data?.scenarios ?? {})
  const [pick, setPick] = useState<string | null>(null)
  const [seedIdx, setSeedIdx] = useState(0)
  const name = pick ?? names[0]
  const runs = (name && q.data?.scenarios[name]) || []
  const run = runs[Math.min(seedIdx, Math.max(runs.length - 1, 0))]
  const chart = (run?.looks ?? []).map((l) => ({
    n: l.n,
    uplift: l.uplift,
    band: l.lo === null || l.hi === null ? null : [l.lo, l.hi],
    lo: l.lo,
    hi: l.hi,
  }))

  return (
    <div className="mx-auto max-w-6xl space-y-6 p-4 sm:p-6">
      <header>
        <h1 className="text-2xl font-semibold text-ink">Experiments</h1>
        <p className="mt-1 max-w-3xl text-ink-muted">
          Two engines see the same shoppers; each learns from its own traffic. An always-valid
          sequential test (mSPRT) lets you check results at any time without inflating false
          positives, and guardrails can veto a win.
        </p>
      </header>

      {q.isLoading && <Skeleton className="h-64 w-full" />}
      {q.isError && (
        <Card role="status">
          <p className="text-ink">
            No experiment results yet. Run <code>make abtest</code> to generate them.
          </p>
        </Card>
      )}

      {q.data && (
        <>
          <Card>
            <h2 className="text-lg font-semibold text-ink">Scenarios</h2>
            <div className="mt-3 overflow-x-auto" role="region" aria-label="Scenarios" tabIndex={0}>
              <table className="w-full text-left text-sm">
                <thead className="text-ink-muted">
                  <tr>
                    <th className="py-2 pr-4">Scenario</th>
                    <th className="pr-4">Verdicts across {q.data.seeds.length} seeds</th>
                    <th className="pr-4">Median stop</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {names.map((n) => {
                    const rs = q.data.scenarios[n] ?? []
                    const counts: Record<string, number> = {}
                    rs.forEach((r) => (counts[r.verdict] = (counts[r.verdict] ?? 0) + 1))
                    const stops = rs.map((r) => r.stopped_at).sort((a, b) => a - b)
                    return (
                      <tr key={n} className="border-t border-line">
                        <td className="py-2 pr-4 text-ink">{n}</td>
                        <td className="pr-4">
                          <div className="flex flex-wrap gap-1">
                            {Object.entries(counts).map(([v, c]) => (
                              <span key={v} className="inline-flex items-center gap-1">
                                {verdictBadge(v)}
                                <span className="text-ink-muted">×{c}</span>
                              </span>
                            ))}
                          </div>
                        </td>
                        <td className="pr-4 tabular-nums text-ink">
                          {stops[Math.floor(stops.length / 2)]?.toLocaleString()}
                        </td>
                        <td>
                          <button
                            type="button"
                            className="rounded-lg px-2 py-1 text-brand-ink underline"
                            onClick={() => {
                              setPick(n)
                              setSeedIdx(0)
                            }}
                          >
                            Inspect
                          </button>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </Card>

          {run && (
            <Card>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-lg font-semibold text-ink">{name}</h2>
                <label className="text-sm text-ink-muted">
                  Seed{' '}
                  <select
                    className="rounded-lg border border-line bg-bg px-2 py-1 text-ink"
                    value={seedIdx}
                    onChange={(e) => setSeedIdx(Number(e.target.value))}
                  >
                    {runs.map((r, i) => (
                      <option key={r.seed} value={i}>
                        {r.seed}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <p className="mt-2 flex flex-wrap items-center gap-2 text-ink">
                {verdictBadge(run.verdict)} <span>{run.reason}</span>
                <span className="text-ink-muted">
                  Stopped after {run.stopped_at.toLocaleString()} checkouts.
                </span>
              </p>
              <div
                className="mt-4 h-64"
                role="img"
                aria-label="Revenue uplift per checkout with always-valid confidence sequence"
              >
                <ResponsiveContainer>
                  <LineChart data={chart}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--color-line)" />
                    <XAxis dataKey="n" tick={{ fill: 'var(--color-ink-muted)', fontSize: 12 }} />
                    <YAxis tick={{ fill: 'var(--color-ink-muted)', fontSize: 12 }} />
                    <Tooltip />
                    <ReferenceLine y={0} stroke="var(--color-ink-muted)" />
                    <Line
                      dataKey="hi"
                      stroke="#94a3b8"
                      dot={false}
                      strokeDasharray="4 3"
                      name="upper bound"
                    />
                    <Line
                      dataKey="lo"
                      stroke="#94a3b8"
                      dot={false}
                      strokeDasharray="4 3"
                      name="lower bound"
                    />
                    <Line
                      dataKey="uplift"
                      stroke="#16a34a"
                      strokeWidth={2}
                      dot={false}
                      name="uplift"
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <h3 className="mt-4 font-semibold text-ink">Guardrails</h3>
              <ul className="mt-2 grid gap-2 sm:grid-cols-3">
                {run.guardrails.map((g) => (
                  <li key={g.key} className="rounded-lg bg-bg p-3 text-sm ring-1 ring-line">
                    <div className="flex items-center justify-between text-ink">
                      {g.label}
                      <Badge tone={g.ok ? 'good' : 'bad'}>{g.ok ? 'Holds' : 'Breached'}</Badge>
                    </div>
                    <div className="mt-1 text-ink-muted">
                      control {g.control.toFixed(3)} · treatment {g.treatment.toFixed(3)} ·{' '}
                      {g.limit}
                    </div>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </>
      )}
    </div>
  )
}
