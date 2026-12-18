import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import type { CampaignCreate } from '../api/types'
import { MoneyFlow } from '../components/MoneyFlow'
import { Badge, Button, Card } from '../components/ui'
import { money, pct } from '../lib/format'

const VERTICALS = ['ticketing', 'apparel', 'travel', 'electronics', 'food']
const input =
  'mt-1 w-full rounded-lg border border-line bg-bg px-3 py-2 text-ink outline-none focus:ring-2 focus:ring-brand'

const EMPTY: CampaignCreate = {
  advertiser_id: 'streambox',
  title: '',
  body: '',
  cta: 'Claim it',
  category: 'streaming',
  kind: 'offer',
  bid: 20,
  daily_budget: 100,
  verticals: ['ticketing'],
  price: 0,
  discount: 0,
}

export function Studio() {
  const qc = useQueryClient()
  const [f, setF] = useState<CampaignCreate>(EMPTY)
  const [err, setErr] = useState<string | null>(null)
  const camps = useQuery({ queryKey: ['campaigns'], queryFn: api.campaigns, refetchInterval: 4000 })
  const advertisers = [...new Map((camps.data ?? []).map((c) => [c.advertiser_id, c.advertiser]))]
  const create = useMutation({
    mutationFn: api.createCampaign,
    onSuccess: () => {
      setErr(null)
      setF({ ...EMPTY, advertiser_id: f.advertiser_id })
      void qc.invalidateQueries({ queryKey: ['campaigns'] })
    },
    onError: (e) => setErr((e as Error).message),
  })
  const patch = useMutation({
    mutationFn: (p: { id: string; b: Parameters<typeof api.patchCampaign>[1] }) =>
      api.patchCampaign(p.id, p.b),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['campaigns'] }),
  })
  const set = <K extends keyof CampaignCreate>(k: K, v: CampaignCreate[K]) =>
    setF((x) => ({ ...x, [k]: v }))
  const submit = (e: FormEvent) => {
    e.preventDefault()
    create.mutate(f)
  }
  const launched = (camps.data ?? []).filter((c) => c.campaign)
  const where = f.kind === 'addon' ? 'Cart Boost' : f.kind === 'perk' ? 'Pay Perk' : 'Confirmation'
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <header>
        <h1 className="text-3xl font-bold">Campaign Studio</h1>
        <p className="mt-1 text-muted">
          Launch an offer as a fictional advertiser. It is live for shoppers within a second. The
          ranking value is P(accept) × bid × quality, so a higher bid helps but cannot buy its way
          past an offer shoppers dismiss.
        </p>
      </header>
      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <Card aria-label="New campaign">
          <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2" data-testid="campaign-form">
            <label className="text-sm font-medium">
              Advertiser
              <select
                className={input}
                value={f.advertiser_id}
                onChange={(e) => set('advertiser_id', e.target.value)}
              >
                {advertisers.map(([id, name]) => (
                  <option key={id} value={id}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-sm font-medium">
              Placement
              <select
                className={input}
                value={f.kind}
                onChange={(e) => set('kind', e.target.value as CampaignCreate['kind'])}
              >
                <option value="offer">Confirmation and order status</option>
                <option value="addon">Cart Boost (add-on)</option>
                <option value="perk">Pay Perk (discount)</option>
              </select>
            </label>
            <label className="text-sm font-medium sm:col-span-2">
              Headline
              <input
                className={input}
                required
                minLength={3}
                maxLength={60}
                value={f.title}
                onChange={(e) => set('title', e.target.value)}
                name="title"
              />
            </label>
            <label className="text-sm font-medium sm:col-span-2">
              Body
              <input
                className={input}
                required
                minLength={3}
                maxLength={140}
                value={f.body}
                onChange={(e) => set('body', e.target.value)}
                name="body"
              />
            </label>
            <label className="text-sm font-medium">
              Button text
              <input
                className={input}
                required
                maxLength={24}
                value={f.cta}
                onChange={(e) => set('cta', e.target.value)}
              />
            </label>
            <label className="text-sm font-medium">
              Category
              <input
                className={input}
                value={f.category}
                pattern="[a-z][a-z0-9_]{1,23}"
                onChange={(e) => set('category', e.target.value)}
              />
            </label>
            <label className="text-sm font-medium">
              Bid per accepted offer ($)
              <input
                className={input}
                type="number"
                min={0.5}
                max={100}
                step={0.5}
                value={f.bid}
                onChange={(e) => set('bid', Number(e.target.value))}
                name="bid"
              />
            </label>
            <label className="text-sm font-medium">
              Daily budget ($, 0 = none)
              <input
                className={input}
                type="number"
                min={0}
                max={5000}
                value={f.daily_budget}
                onChange={(e) => set('daily_budget', Number(e.target.value))}
              />
            </label>
            {f.kind === 'addon' && (
              <label className="text-sm font-medium">
                Add-on price ($)
                <input
                  className={input}
                  type="number"
                  min={1}
                  value={f.price}
                  onChange={(e) => set('price', Number(e.target.value))}
                />
              </label>
            )}
            {f.kind === 'perk' && (
              <label className="text-sm font-medium">
                Shopper discount ($, below the bid)
                <input
                  className={input}
                  type="number"
                  min={1}
                  value={f.discount}
                  onChange={(e) => set('discount', Number(e.target.value))}
                />
              </label>
            )}
            <fieldset className="sm:col-span-2">
              <legend className="text-sm font-medium">Show in</legend>
              <div className="mt-1 flex flex-wrap gap-3">
                {VERTICALS.map((v) => (
                  <label key={v} className="flex items-center gap-1.5 text-sm">
                    <input
                      type="checkbox"
                      checked={f.verticals.includes(v)}
                      onChange={(e) =>
                        set(
                          'verticals',
                          e.target.checked
                            ? [...f.verticals, v]
                            : f.verticals.filter((x) => x !== v),
                        )
                      }
                    />
                    {v}
                  </label>
                ))}
              </div>
            </fieldset>
            {err && (
              <p role="alert" className="text-sm text-red-600 sm:col-span-2">
                {err}
              </p>
            )}
            <div className="sm:col-span-2">
              <Button type="submit" data-testid="launch" disabled={create.isPending}>
                Launch campaign
              </Button>
            </div>
          </form>
        </Card>
        <Card aria-label="Preview" className="h-fit">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted">
            Preview · {where}
          </p>
          <h2 className="mt-2 text-lg font-bold">{f.title || 'Your headline'}</h2>
          <p className="text-sm text-muted">{f.body || 'Your body text appears here.'}</p>
          <p className="mt-3 inline-block rounded-lg bg-brand px-3 py-1.5 text-sm font-bold text-white">
            {f.cta || 'Button'}
          </p>
          <p className="mt-3 text-xs text-muted tnum">
            You pay {money(f.bid)} per accepted offer.
            {f.kind === 'perk' &&
              f.discount > 0 &&
              ` ${money(f.discount)} of it is the shopper's discount.`}
          </p>
        </Card>
      </div>

      <Card aria-label="Your campaigns">
        <h2 className="mb-3 text-lg font-semibold">Campaigns you launched</h2>
        {launched.length === 0 ? (
          <p className="text-sm text-muted">None yet. Launch one above.</p>
        ) : (
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Campaigns table">
            <table className="w-full text-sm" data-testid="campaign-table">
              <thead className="text-left text-muted">
                <tr>
                  <th className="py-1 pr-3">Campaign</th>
                  <th className="pr-3">Where</th>
                  <th className="pr-3">Bid</th>
                  <th className="pr-3">Shown</th>
                  <th className="pr-3">Accept</th>
                  <th className="pr-3">Spend today</th>
                  <th className="pr-3">Quality</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {launched.map((c) => (
                  <tr key={c.offer_id} className="border-t border-line">
                    <td className="py-2 pr-3 font-medium">
                      {c.title} {c.paused && <Badge tone="warn">Paused</Badge>}
                    </td>
                    <td className="pr-3">{c.placements.join(', ')}</td>
                    <td className="pr-3 tnum">{money(c.bid)}</td>
                    <td className="pr-3 tnum">{c.shown}</td>
                    <td className="pr-3 tnum">
                      {c.accept_rate === null ? 'n/a' : pct(c.accept_rate, 1)}
                    </td>
                    <td className="pr-3 tnum">
                      {money(c.spent_today)}
                      {c.daily_budget ? ` / ${money(c.daily_budget)}` : ''}
                    </td>
                    <td className="pr-3 tnum">{c.quality.toFixed(2)}</td>
                    <td className="space-x-2 whitespace-nowrap py-1">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => patch.mutate({ id: c.offer_id, b: { paused: !c.paused } })}
                      >
                        {c.paused ? 'Resume' : 'Pause'}
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() =>
                          patch.mutate({
                            id: c.offer_id,
                            b: { bid: Math.round((c.bid + 5) * 2) / 2 },
                          })
                        }
                      >
                        Bid +$5
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      <Card aria-label="Money flow">
        <h2 className="mb-3 text-lg font-semibold">Where the money goes</h2>
        <MoneyFlow />
      </Card>
    </div>
  )
}
