import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../../api/client'
import type { Device } from '../../api/types'
import { WEEKDAYS, hourLabel, titleCase } from '../../lib/format'
import { useSession } from '../../stores/session'

export const POLICIES: { id: string; label: string }[] = [
  { id: 'lin_ts', label: 'Thompson sampling (warm start)' },
  { id: 'lin_ts_cold', label: 'Thompson sampling (cold start)' },
  { id: 'lin_ts_discounted', label: 'Thompson sampling (discounted)' },
  { id: 'eps_greedy', label: 'ε-greedy' },
  { id: 'logistic', label: 'Logistic regression' },
  { id: 'gbm', label: 'Gradient boosting' },
  { id: 'popularity', label: 'Popularity' },
  { id: 'random', label: 'Random' },
]

const selectCls =
  'rounded-lg border border-white/15 bg-white/10 px-2.5 py-1.5 text-sm text-white focus:bg-white/20 [&>option]:text-slate-900'

export function ShopperSwitcher() {
  const { state, dispatch } = useSession()
  const qc = useQueryClient()
  const { data } = useQuery({ queryKey: ['shoppers'], queryFn: api.shoppers })
  const create = useMutation({
    mutationFn: () =>
      api.createShopper(`Guest ${Math.floor(Math.random() * 900 + 100)}`, state.device),
    onSuccess: (s) => {
      void qc.invalidateQueries({ queryKey: ['shoppers'] })
      dispatch({ type: 'shopper', id: s.shopper_id })
    },
  })
  const reset = useMutation({
    mutationFn: () => api.resetData(state.shopperId),
    onSuccess: () => void qc.invalidateQueries(),
  })
  const current = data?.find((s) => s.shopper_id === state.shopperId)
  return (
    <div className="flex flex-wrap items-center gap-2">
      <label className="flex items-center gap-2 text-xs uppercase tracking-wide text-white/80">
        Shopper
        <select
          aria-label="Shopper"
          className={selectCls}
          value={state.shopperId}
          onChange={(e) => dispatch({ type: 'shopper', id: e.target.value })}
        >
          {(data ?? []).map((s) => (
            <option key={s.shopper_id} value={s.shopper_id}>
              {s.name} · {s.segment}
              {s.persona ? ` (${titleCase(s.persona)})` : ''}
            </option>
          ))}
        </select>
      </label>
      <button
        type="button"
        className="rounded-lg border border-white/15 px-2.5 py-1.5 text-sm text-white/90 hover:bg-white/10"
        onClick={() => create.mutate()}
      >
        New guest
      </button>
      <button
        type="button"
        title="Erase this shopper's orders, responses and learned preferences"
        className="rounded-lg border border-white/15 px-2.5 py-1.5 text-sm text-white/90 hover:bg-white/10"
        onClick={() => {
          if (window.confirm(`Reset all data for ${current?.name ?? 'this shopper'}?`))
            reset.mutate()
        }}
      >
        Reset my data
      </button>
    </div>
  )
}

export function ClockControl() {
  const { state, dispatch, hour, weekday, travel, now } = useSession()
  const [open, setOpen] = useState(false)
  const mm = String(now.getMinutes()).padStart(2, '0')
  return (
    <div className="relative">
      <button
        type="button"
        aria-expanded={open}
        aria-haspopup="dialog"
        onClick={() => setOpen((o) => !o)}
        className={`flex items-center gap-2 rounded-lg border px-2.5 py-1.5 text-sm tnum ${
          travel
            ? 'border-amber-300 bg-amber-300/20 text-amber-100'
            : 'border-white/15 text-white/90 hover:bg-white/10'
        }`}
      >
        <svg
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <circle cx="12" cy="12" r="9" />
          <path d="M12 7v5l3 2" />
        </svg>
        <span>
          {travel ? hourLabel(hour) : `${String(hour).padStart(2, '0')}:${mm}`} {WEEKDAYS[weekday]}
        </span>
        {travel && (
          <span className="rounded bg-amber-300 px-1.5 text-[10px] font-bold uppercase text-slate-900">
            travel
          </span>
        )}
      </button>
      {open && (
        <div
          role="dialog"
          aria-label="Clock and time travel"
          className="absolute left-0 top-full z-30 mt-2 w-72 rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-800 shadow-xl"
        >
          <fieldset className="mb-3 flex gap-2">
            <legend className="sr-only">Clock mode</legend>
            {(['real', 'travel'] as const).map((m) => (
              <button
                key={m}
                type="button"
                aria-pressed={state.clock.mode === m}
                onClick={() => dispatch({ type: 'clock', clock: { mode: m } })}
                className={`flex-1 rounded-lg border px-3 py-1.5 ${
                  state.clock.mode === m
                    ? 'border-slate-900 bg-slate-900 text-white'
                    : 'border-slate-200 hover:bg-slate-50'
                }`}
              >
                {m === 'real' ? 'Real clock' : 'Time travel'}
              </button>
            ))}
          </fieldset>
          <label className="block text-xs font-medium text-slate-600">
            Hour: <span className="tnum text-slate-900">{hourLabel(state.clock.hour)}</span>
            <input
              aria-label="Hour of day"
              type="range"
              min={0}
              max={23}
              value={state.clock.hour}
              onChange={(e) =>
                dispatch({ type: 'clock', clock: { mode: 'travel', hour: Number(e.target.value) } })
              }
              className="mt-1 w-full accent-indigo-600"
            />
          </label>
          <label className="mt-3 block text-xs font-medium text-slate-600">
            Weekday
            <select
              aria-label="Weekday"
              value={state.clock.weekday}
              onChange={(e) =>
                dispatch({
                  type: 'clock',
                  clock: { mode: 'travel', weekday: Number(e.target.value) },
                })
              }
              className="mt-1 block w-full rounded-lg border border-slate-200 px-2 py-1.5"
            >
              {WEEKDAYS.map((d, i) => (
                <option key={d} value={i}>
                  {d}
                </option>
              ))}
            </select>
          </label>
          <p className="mt-3 text-xs text-slate-600">
            Time travel changes the hour and weekday the engine sees. Exposure history and budgets
            still use the real time.
          </p>
        </div>
      )}
    </div>
  )
}

export function DeviceToggle() {
  const { state, dispatch } = useSession()
  const devices: Device[] = ['mobile', 'desktop', 'tablet']
  return (
    <div
      role="group"
      aria-label="Device"
      className="flex overflow-hidden rounded-lg border border-white/15"
    >
      {devices.map((d) => (
        <button
          key={d}
          type="button"
          aria-pressed={state.device === d}
          onClick={() => dispatch({ type: 'device', device: d })}
          className={`px-2.5 py-1.5 text-sm capitalize ${
            state.device === d ? 'bg-white text-slate-900' : 'text-white/80 hover:bg-white/10'
          }`}
        >
          {d}
        </button>
      ))}
    </div>
  )
}

export function PolicySelect() {
  const { state, dispatch } = useSession()
  return (
    <label className="flex items-center gap-2 text-xs uppercase tracking-wide text-white/80">
      Policy
      <select
        aria-label="Policy"
        className={selectCls}
        value={state.policy}
        onChange={(e) => dispatch({ type: 'policy', policy: e.target.value })}
      >
        {POLICIES.map((p) => (
          <option key={p.id} value={p.id}>
            {p.label}
          </option>
        ))}
      </select>
    </label>
  )
}

export function ConsentToggle() {
  const { state, dispatch } = useSession()
  const on = state.consent === 'contextual'
  return (
    <label className="flex items-center gap-2 text-xs uppercase tracking-wide text-white/80">
      Privacy
      <select
        aria-label="Privacy"
        className={selectCls}
        value={state.consent}
        onChange={(e) =>
          dispatch({ type: 'consent', consent: e.target.value as 'full' | 'contextual' })
        }
      >
        <option value="full">Personalized</option>
        <option value="contextual">Contextual only</option>
      </select>
      <span className="sr-only">{on ? 'No personal history is used' : 'History is used'}</span>
    </label>
  )
}

export function ControlsBar() {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-white/10 px-4 py-2.5 sm:px-6">
      <ShopperSwitcher />
      <ClockControl />
      <DeviceToggle />
      <PolicySelect />
      <ConsentToggle />
    </div>
  )
}
