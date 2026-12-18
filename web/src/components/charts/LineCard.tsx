import type { ReactNode } from 'react'
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { colorFor } from './colors'

export interface XY {
  x: number[]
  y: number[]
}

/** Merge several {x,y} series into Recharts rows keyed by x. */
export function mergeSeries(series: Record<string, XY>): Record<string, number>[] {
  const rows = new Map<number, Record<string, number>>()
  for (const [name, s] of Object.entries(series)) {
    s.x.forEach((x, i) => {
      const row = rows.get(x) ?? { x }
      const y = s.y[i]
      if (y !== undefined) row[name] = y
      rows.set(x, row)
    })
  }
  return [...rows.values()].sort((a, b) => (a.x ?? 0) - (b.x ?? 0))
}

export function LineCard({
  title,
  subtitle,
  series,
  xLabel,
  yFormat = (v: number) => v.toFixed(2),
  refLines = [],
  empty,
  height = 260,
  note,
}: {
  title: string
  subtitle?: string
  series: Record<string, XY>
  xLabel?: string
  yFormat?: (v: number) => string
  refLines?: { x: number; label: string }[]
  empty?: ReactNode
  height?: number
  note?: ReactNode
}) {
  const data = mergeSeries(series)
  return (
    <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-black/5">
      <h3 className="font-semibold">{title}</h3>
      {subtitle && <p className="mb-2 text-xs text-slate-600">{subtitle}</p>}
      {data.length === 0 ? (
        <div className="flex items-center justify-center text-sm text-slate-600" style={{ height }}>
          {empty ?? 'No data yet.'}
        </div>
      ) : (
        <div style={{ height }} role="img" aria-label={`${title} line chart`}>
          <ResponsiveContainer>
            <LineChart data={data} margin={{ left: 0, right: 12, top: 8 }}>
              <CartesianGrid strokeOpacity={0.25} />
              <XAxis
                dataKey="x"
                type="number"
                domain={['dataMin', 'dataMax']}
                fontSize={11}
                label={
                  xLabel
                    ? { value: xLabel, position: 'insideBottom', offset: -2, fontSize: 11 }
                    : undefined
                }
              />
              <YAxis fontSize={11} tickFormatter={yFormat} width={52} />
              <Tooltip
                formatter={(v) => (typeof v === 'number' ? yFormat(v) : String(v))}
                labelFormatter={(l) => `${xLabel ?? 'x'}: ${String(l)}`}
              />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              {refLines.map((r) => (
                <ReferenceLine
                  key={`${r.x}-${r.label}`}
                  x={r.x}
                  stroke="#ef4444"
                  strokeDasharray="4 3"
                  label={{ value: r.label, fontSize: 10, fill: '#ef4444', position: 'top' }}
                />
              ))}
              {Object.keys(series).map((k) => (
                <Line
                  key={k}
                  type="monotone"
                  dataKey={k}
                  stroke={colorFor(k)}
                  dot={false}
                  strokeWidth={2}
                  isAnimationActive={false}
                  connectNulls
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
      {note && <p className="mt-2 text-xs text-slate-600">{note}</p>}
    </section>
  )
}
