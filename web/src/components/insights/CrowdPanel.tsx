import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../../api/client'
import type { SimJob } from '../../api/types'
import { POLICIES } from '../controls/ControlsBar'

const btn =
  'rounded-lg px-3.5 py-2 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-50'

export function CrowdPanel() {
  const qc = useQueryClient()
  const status = useQuery({
    queryKey: ['sim-status'],
    queryFn: api.simStatus,
    refetchInterval: 3000,
  })
  const [n, setN] = useState(1000)
  const [policy, setPolicy] = useState('lin_ts')
  const [job, setJob] = useState<SimJob | null>(null)
  const [title, setTitle] = useState('Cinema Pass, first month free')
  const [payout, setPayout] = useState(18)
  const [msg, setMsg] = useState<string | null>(null)
  const timer = useRef<ReturnType<typeof setInterval> | null>(null)

  useEffect(
    () => () => {
      if (timer.current) clearInterval(timer.current)
    },
    [],
  )

  const refreshAll = () => void qc.invalidateQueries()
  const run = useMutation({
    mutationFn: () => api.simCrowd(n, policy),
    onSuccess: (j) => {
      setJob(j)
      setMsg(null)
      timer.current = setInterval(() => {
        void api.simJob(j.job_id).then((u) => {
          setJob(u)
          if (u.status !== 'running') {
            if (timer.current) clearInterval(timer.current)
            refreshAll()
          }
        })
      }, 400)
    },
    onError: (e) => setMsg((e as Error).message),
  })
  const drift = useMutation({
    mutationFn: (v: string) => api.simDrift(v),
    onSuccess: (r) => {
      setMsg(`Hidden rule switched to ${r.rule_version}. The service was not told.`)
      refreshAll()
    },
  })
  const cold = useMutation({
    mutationFn: () => api.simColdStart(title, payout),
    onSuccess: (r) => {
      setMsg(
        `Launched “${r.title}” (${r.offer_id}). It has zero history. Run a crowd to watch it get ranked.`,
      )
      refreshAll()
    },
    onError: (e) => setMsg((e as Error).message),
  })
  const reset = useMutation({
    mutationFn: () => api.simReset(),
    onSuccess: () => {
      setJob(null)
      setMsg('Crowd data and learned model state were reset.')
      refreshAll()
    },
  })

  const available = status.data?.available
  const running = job?.status === 'running'
  const v = status.data?.rule_version ?? 'rule_v1'
  return (
    <section
      aria-label="Simulated crowd"
      className="rounded-2xl bg-slate-900 p-5 text-white shadow-lg"
      data-testid="crowd-panel"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">Simulated crowd</h2>
          <p className="text-sm text-white/65">
            Background shoppers replayed from real order histories. Their accept/ignore choices come
            from a hidden rule the service never sees. They teach the same models you are using.
          </p>
        </div>
        <span className="rounded-full bg-white/10 px-3 py-1 text-xs tnum">hidden rule: {v}</span>
      </div>
      {!available ? (
        <p className="mt-4 text-sm text-amber-300">The simulator is not attached to this server.</p>
      ) : (
        <div className="mt-4 grid gap-5 md:grid-cols-3">
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-white/60">
              Run a crowd
            </h3>
            <div className="flex flex-wrap items-center gap-2">
              <label className="text-sm">
                <span className="sr-only">Number of shoppers</span>
                <select
                  aria-label="Number of shoppers"
                  value={n}
                  onChange={(e) => setN(Number(e.target.value))}
                  className="rounded-lg bg-white/10 px-2 py-2 text-sm [&>option]:text-slate-900"
                >
                  {[200, 1000, 5000, 20000].map((x) => (
                    <option key={x} value={x}>
                      {x.toLocaleString()} shoppers
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-sm">
                <span className="sr-only">Crowd policy</span>
                <select
                  aria-label="Crowd policy"
                  value={policy}
                  onChange={(e) => setPolicy(e.target.value)}
                  className="rounded-lg bg-white/10 px-2 py-2 text-sm [&>option]:text-slate-900"
                >
                  {POLICIES.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.label}
                    </option>
                  ))}
                </select>
              </label>
              <button
                type="button"
                data-testid="run-crowd"
                className={`${btn} bg-amber-300 text-slate-900`}
                disabled={running || run.isPending}
                onClick={() => run.mutate()}
              >
                {running ? 'Running…' : 'Run crowd'}
              </button>
            </div>
            {job && (
              <div className="mt-3" role="status">
                <div className="h-2 overflow-hidden rounded bg-white/15">
                  <div
                    className="h-full bg-amber-300 transition-all"
                    style={{ width: `${(job.done / Math.max(job.total, 1)) * 100}%` }}
                  />
                </div>
                <p className="mt-1 text-xs text-white/70 tnum">
                  {job.done.toLocaleString()} / {job.total.toLocaleString()} · {job.status}
                  {job.message ? `: ${job.message}` : ''}
                </p>
              </div>
            )}
          </div>
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-white/60">
              Drift
            </h3>
            <p className="mb-2 text-sm text-white/65">
              Change what shoppers actually want (parking demand collapses, delivery free-week gets
              hot in the evening).
            </p>
            <button
              type="button"
              data-testid="toggle-drift"
              className={`${btn} bg-white/15 hover:bg-white/25`}
              onClick={() => drift.mutate(v === 'rule_v1' ? 'rule_v2' : 'rule_v1')}
            >
              Switch to {v === 'rule_v1' ? 'rule_v2 (drift)' : 'rule_v1'}
            </button>
          </div>
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-white/60">
              Cold start
            </h3>
            <div className="space-y-2">
              <input
                aria-label="New offer title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-lg bg-white/10 px-3 py-2 text-sm"
              />
              <div className="flex items-center gap-2">
                <label className="text-sm text-white/70">
                  Payout $
                  <input
                    aria-label="New offer payout"
                    type="number"
                    min={1}
                    value={payout}
                    onChange={(e) => setPayout(Number(e.target.value))}
                    className="ml-1 w-20 rounded-lg bg-white/10 px-2 py-1.5 text-sm"
                  />
                </label>
                <button
                  type="button"
                  data-testid="launch-offer"
                  className={`${btn} bg-white/15 hover:bg-white/25`}
                  onClick={() => cold.mutate()}
                >
                  Launch new offer
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-white/10 pt-3">
        <p className="text-sm text-amber-200" role="status">
          {msg}
        </p>
        <button
          type="button"
          className="text-sm text-white/70 underline hover:text-white"
          onClick={() => reset.mutate()}
        >
          Reset crowd data and learned models
        </button>
      </div>
    </section>
  )
}
