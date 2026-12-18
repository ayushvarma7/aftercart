import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../../api/client'
import type { DecideRequest, DecideResponse, Device } from '../../api/types'
import { hourLabel, pct } from '../../lib/format'

/** Dry-run the same order under different conditions; nothing is logged or learned. */
export function WhatIf({ req, res }: { req: DecideRequest; res: DecideResponse }) {
  const [hour, setHour] = useState(req.client_time.local_hour)
  const [device, setDevice] = useState<Device>(req.device)
  const [debounced, setDebounced] = useState({ hour, device })
  useEffect(() => {
    const t = setTimeout(() => setDebounced({ hour, device }), 200)
    return () => clearTimeout(t)
  }, [hour, device])
  const q = useQuery({
    queryKey: [
      'whatif',
      req.shopper_id,
      req.retailer_id,
      debounced.hour,
      debounced.device,
      res.decision_id,
    ],
    queryFn: () =>
      api.whatif({
        ...req,
        device: debounced.device,
        client_time: { ...req.client_time, local_hour: debounced.hour, time_travel: true },
      }),
    placeholderData: (prev) => prev,
  })
  const base = res.explanation.candidates.filter((c) => c.eligible)
  const baseRank = new Map(base.map((c, i) => [c.offer_id, i]))
  const now = (q.data?.explanation.candidates ?? []).filter((c) => c.eligible).slice(0, 6)
  return (
    <div data-testid="whatif" className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block text-sm font-medium">
          Hour of day: <span className="tnum">{hourLabel(hour)}</span>
          <input
            type="range"
            min={0}
            max={23}
            value={hour}
            aria-label="What-if hour"
            onChange={(e) => setHour(Number(e.target.value))}
            className="mt-2 w-full"
          />
        </label>
        <div role="group" aria-label="What-if device" className="flex items-end gap-2">
          {(['mobile', 'desktop', 'tablet'] as Device[]).map((d) => (
            <button
              key={d}
              type="button"
              aria-pressed={device === d}
              onClick={() => setDevice(d)}
              className="rounded-lg border border-current/25 px-3 py-1.5 text-sm font-medium aria-pressed:bg-[var(--ink)] aria-pressed:text-[var(--bg)]"
            >
              {d}
            </button>
          ))}
        </div>
      </div>
      <ol className="space-y-1 text-sm" aria-label="What-if ranking">
        {now.map((c, i) => {
          const prev = baseRank.get(c.offer_id)
          const arrow = prev === undefined ? 'new' : prev > i ? '↑' : prev < i ? '↓' : '·'
          return (
            <li key={c.offer_id} className="flex items-center gap-2">
              <span className="w-5 text-right tnum opacity-80">{i + 1}</span>
              <span
                className={
                  arrow === '↑'
                    ? 'text-[color:var(--good)]'
                    : arrow === '↓'
                      ? 'text-[color:var(--bad)]'
                      : 'opacity-80'
                }
              >
                {arrow}
              </span>
              <span className={i === 0 ? 'font-semibold' : ''}>{c.title}</span>
              <span className="ml-auto tnum opacity-90">{pct(c.p ?? 0, 1)}</span>
            </li>
          )
        })}
      </ol>
      <p className="text-xs opacity-90">
        Dry run: scored by the live model with the same shopper history. No decision is recorded and
        nothing is learned. Arrows compare against the ranking you actually got.
      </p>
    </div>
  )
}
