import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client'
import { MoneyFlow } from '../components/MoneyFlow'
import { Badge, Button, Card } from '../components/ui'
import { money, pct, titleCase } from '../lib/format'

const PL_NAME: Record<string, string> = {
  cart: 'Cart Boost',
  payment: 'Pay Perk',
  confirmation: 'Confirmation',
  order_status: 'Order status',
}
const input =
  'mt-1 w-full rounded-lg border border-line bg-bg px-3 py-2 text-ink outline-none focus:ring-2 focus:ring-brand'

export function Partner() {
  const { retailerId = 'stagepass' } = useParams()
  const nav = useNavigate()
  const qc = useQueryClient()
  const stores = useQuery({ queryKey: ['stores'], queryFn: api.stores })
  const settings = useQuery({
    queryKey: ['rsettings', retailerId],
    queryFn: () => api.retailerSettings(retailerId),
  })
  const report = useQuery({
    queryKey: ['rreport', retailerId],
    queryFn: () => api.retailerReport(retailerId),
    refetchInterval: 4000,
  })
  const [cap, setCap] = useState(4)
  const [maxAb, setMaxAb] = useState(2)
  const [pls, setPls] = useState<string[]>([])
  const [excl, setExcl] = useState('')
  useEffect(() => {
    const s = settings.data
    if (!s) return
    setCap(s.max_offers_per_session)
    setMaxAb(+(s.max_abandon_rate * 100).toFixed(1))
    setPls(s.placements_enabled)
    setExcl(s.excluded_categories.join(', '))
  }, [settings.data])
  const save = useMutation({
    mutationFn: () =>
      api.saveRetailerSettings(retailerId, {
        max_offers_per_session: cap,
        max_abandon_rate: maxAb / 100,
        placements_enabled: pls,
        excluded_categories: excl
          .split(',')
          .map((x) => x.trim())
          .filter(Boolean),
        excluded_advertisers: settings.data?.excluded_advertisers ?? [],
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['rsettings'] })
      void qc.invalidateQueries({ queryKey: ['rreport'] })
    },
  })
  const rows = report.data?.placements ?? []
  const total = rows.reduce((a, r) => a + r.retailer_revenue, 0)
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold">Partner Console</h1>
          <p className="mt-1 text-muted">
            Retailer view. Change a guardrail and shoppers see the difference on their next order.
          </p>
        </div>
        <label className="text-sm font-medium">
          Retailer
          <select
            className={input}
            value={retailerId}
            onChange={(e) => nav(`/partner/${e.target.value}`)}
            aria-label="Retailer"
          >
            {(stores.data ?? []).map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
      </header>

      <Card aria-label="Performance by placement">
        <div className="mb-3 flex items-baseline justify-between">
          <h2 className="text-lg font-semibold">Performance by placement</h2>
          <span className="text-sm text-muted tnum">Your share so far: {money(total)}</span>
        </div>
        <div
          className="overflow-x-auto"
          tabIndex={0}
          role="region"
          aria-label="Placement performance table"
        >
          <table className="w-full text-sm" data-testid="placement-report">
            <thead className="text-left text-muted">
              <tr>
                <th className="py-1 pr-3">Placement</th>
                <th className="pr-3">Shown</th>
                <th className="pr-3">Accept</th>
                <th className="pr-3">Your revenue</th>
                <th className="pr-3">Checkout abandons</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.placement} className="border-t border-line">
                  <td className="py-2 pr-3 font-medium">{PL_NAME[r.placement]}</td>
                  <td className="pr-3 tnum">{r.shown}</td>
                  <td className="pr-3 tnum">{r.shown ? pct(r.accepts / r.shown, 1) : 'n/a'}</td>
                  <td className="pr-3 tnum">{money(r.retailer_revenue)}</td>
                  <td className="pr-3 tnum">
                    {r.abandon_rate === null ? 'not guarded' : pct(r.abandon_rate, 2)}
                  </td>
                  <td>
                    {!r.enabled ? (
                      <Badge>Off</Badge>
                    ) : r.suppressed ? (
                      <Badge tone="bad">Paused by guardrail</Badge>
                    ) : (
                      <Badge tone="good">Live</Badge>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card aria-label="Guardrails">
        <h2 className="mb-3 text-lg font-semibold">Guardrails</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="text-sm font-medium">
            Most offers one shopper sees per checkout
            <input
              className={input}
              type="number"
              min={1}
              max={8}
              value={cap}
              onChange={(e) => setCap(Number(e.target.value))}
              name="cap"
            />
          </label>
          <label className="text-sm font-medium">
            Pause cart and payment offers above this abandon rate (%)
            <input
              className={input}
              type="number"
              min={0.1}
              max={20}
              step={0.1}
              value={maxAb}
              onChange={(e) => setMaxAb(Number(e.target.value))}
              name="abandon"
            />
          </label>
          <fieldset>
            <legend className="text-sm font-medium">Placements</legend>
            <div className="mt-1 flex flex-wrap gap-3">
              {(settings.data?.all_placements ?? []).map((p) => (
                <label key={p} className="flex items-center gap-1.5 text-sm">
                  <input
                    type="checkbox"
                    checked={pls.includes(p)}
                    onChange={(e) =>
                      setPls(e.target.checked ? [...pls, p] : pls.filter((x) => x !== p))
                    }
                  />
                  {PL_NAME[p]}
                </label>
              ))}
            </div>
          </fieldset>
          <label className="text-sm font-medium">
            Blocked categories (comma separated)
            <input className={input} value={excl} onChange={(e) => setExcl(e.target.value)} />
          </label>
        </div>
        {save.isError && (
          <p role="alert" className="mt-2 text-sm text-red-600">
            {(save.error as Error).message}
          </p>
        )}
        <div className="mt-4 flex items-center gap-3">
          <Button
            data-testid="save-guardrails"
            onClick={() => save.mutate()}
            disabled={save.isPending}
          >
            Save guardrails
          </Button>
          {save.isSuccess && (
            <span role="status" className="text-sm text-muted">
              Saved. Live now.
            </span>
          )}
        </div>
      </Card>

      <Card aria-label="Money flow">
        <h2 className="mb-3 text-lg font-semibold">
          Where {titleCase(retailerId)}’s money comes from
        </h2>
        <MoneyFlow retailerId={retailerId} />
      </Card>
    </div>
  )
}
