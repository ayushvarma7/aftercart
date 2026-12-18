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
import { api } from '../../api/client'
import { Badge, Card } from '../ui'

const TONE = { ok: 'good', warn: 'warn', alert: 'bad' } as const

export function Drift() {
  const q = useQuery({ queryKey: ['drift'], queryFn: api.drift, refetchInterval: 8000 })
  const d = q.data
  return (
    <Card aria-labelledby="drift-h">
      <h2 id="drift-h" className="text-lg font-semibold text-ink">
        Model health
      </h2>
      <p className="mt-1 text-sm text-ink-muted">
        Score drift (population stability index, recent half against earlier half) and live
        calibration. Alerts at PSI above 0.25 or calibration error above 0.05.
      </p>
      {!d && <p className="mt-3 text-ink-muted">Loading…</p>}
      {d && !d.ready && (
        <p className="mt-3 text-ink" data-testid="drift-waiting">
          Waiting for traffic: {d.have} of {d.needed} decisions so far.
        </p>
      )}
      {d?.ready && (
        <div className="mt-3 grid gap-4 md:grid-cols-[14rem_1fr]">
          <dl className="space-y-3 text-sm" data-testid="drift-stats">
            <div>
              <dt className="text-ink-muted">Score drift (PSI)</dt>
              <dd className="flex items-center gap-2 text-ink">
                <span className="text-xl font-semibold tabular-nums">{d.psi.toFixed(3)}</span>
                <Badge tone={TONE[d.psi_level]}>{d.psi_level}</Badge>
              </dd>
            </div>
            <div>
              <dt className="text-ink-muted">Calibration error (ECE)</dt>
              <dd className="flex items-center gap-2 text-ink">
                <span className="text-xl font-semibold tabular-nums">
                  {d.calibration.ece.toFixed(3)}
                </span>
                <Badge tone={TONE[d.ece_level]}>{d.ece_level}</Badge>
              </dd>
            </div>
            <div>
              <dt className="text-ink-muted">Decisions on a fallback tier</dt>
              <dd className="text-xl font-semibold tabular-nums text-ink">
                {(d.degraded_share * 100).toFixed(1)}%
              </dd>
            </div>
          </dl>
          <div
            className="h-56"
            role="img"
            aria-label="Calibration: predicted against observed acceptance"
          >
            <ResponsiveContainer>
              <LineChart data={d.calibration.bins}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--color-line)" />
                <XAxis
                  dataKey="predicted"
                  type="number"
                  domain={[0, 'auto']}
                  tickFormatter={(v: number) => v.toFixed(2)}
                  tick={{ fill: 'var(--color-ink-muted)', fontSize: 12 }}
                />
                <YAxis
                  domain={[0, 'auto']}
                  tickFormatter={(v: number) => v.toFixed(2)}
                  tick={{ fill: 'var(--color-ink-muted)', fontSize: 12 }}
                />
                <Tooltip />
                <ReferenceLine
                  segment={[
                    { x: 0, y: 0 },
                    { x: 0.4, y: 0.4 },
                  ]}
                  stroke="#94a3b8"
                  strokeDasharray="4 3"
                />
                <Line dataKey="observed" stroke="#16a34a" strokeWidth={2} name="observed" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </Card>
  )
}
