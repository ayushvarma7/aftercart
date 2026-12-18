import { useQuery } from '@tanstack/react-query'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api/client'
import { WEEKDAYS, hourLabel, money, pct, timeAgo, titleCase } from '../lib/format'
import { useSession } from '../stores/session'

const BADGE: Record<string, string> = {
  accept: 'bg-green-100 text-green-800',
  ignore: 'bg-slate-200 text-slate-700',
  dismiss: 'bg-red-100 text-red-800',
}

export function Journey() {
  const { state } = useSession()
  const shopper = useQuery({
    queryKey: ['shopper', state.shopperId],
    queryFn: () => api.shopper(state.shopperId),
  })
  const j = useQuery({
    queryKey: ['journey', state.shopperId],
    queryFn: () => api.journey(state.shopperId),
  })
  const offers = useQuery({ queryKey: ['offers'], queryFn: api.offers })
  const title = (id: string) => offers.data?.find((o) => o.offer_id === id)?.title ?? id
  const aff = Object.entries(j.data?.affinity ?? {})
    .map(([k, v]) => ({
      key: k.replace('offer:', '').replace('tag:', '#'),
      v: Number(v.toFixed(2)),
      kind: k.startsWith('offer:') ? 'offer' : 'tag',
    }))
    .sort((a, b) => Math.abs(b.v) - Math.abs(a.v))
    .slice(0, 12)
  const mix = Object.entries(j.data?.offer_mix ?? {}).map(([id, n]) => ({ name: title(id), n }))
  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <h1 className="text-3xl font-bold">{shopper.data?.name ?? 'Shopper'}’s journey</h1>
      <p className="mt-1 text-slate-600">
        {shopper.data?.signals.join(' · ')}. Everything below is saved to this shopper’s history and
        used as a targeting signal on the next order.
      </p>
      <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_340px]">
        <ol className="space-y-3" aria-label="Timeline, newest first" data-testid="timeline">
          {(j.data?.orders ?? []).length === 0 && (
            <li className="rounded-xl bg-white p-6 text-slate-600 shadow-sm">
              No orders yet. Go shopping!
            </li>
          )}
          {(j.data?.orders ?? []).map((o) => (
            <li key={o.order_id} className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-black/5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-semibold">
                  {o.retailer_name}{' '}
                  <span className="font-normal text-slate-600">· {money(o.basket_value)}</span>
                </div>
                <div className="text-xs text-slate-600 tnum">
                  {timeAgo(o.created_at)} · {o.device} · {hourLabel(o.local_hour)}{' '}
                  {WEEKDAYS[o.weekday]}
                  {o.source === 'seed' && ' · from history'}
                </div>
              </div>
              {o.offer_id ? (
                <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-2 text-sm">
                  <span>
                    Offer shown: <strong>{o.offer_title}</strong>
                  </span>
                  <span className="text-slate-600 tnum">
                    P {pct(o.p_accept)} · {o.policy}
                    {o.explore ? ' · exploring' : ''}
                  </span>
                  <span
                    className={`ml-auto rounded-full px-2.5 py-0.5 text-xs font-semibold ${o.outcome ? BADGE[o.outcome] : 'bg-amber-100 text-amber-800'}`}
                  >
                    {o.outcome
                      ? o.outcome === 'ignore'
                        ? 'declined'
                        : o.outcome === 'dismiss'
                          ? 'not relevant'
                          : 'accepted'
                      : 'awaiting response'}
                  </span>
                </div>
              ) : o.decision_id ? (
                <div className="mt-2 border-t border-slate-100 pt-2 text-sm text-slate-600">
                  No offer shown (nothing cleared the relevance floor).
                </div>
              ) : null}
            </li>
          ))}
        </ol>
        <aside className="space-y-6">
          <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-black/5">
            <h2 className="mb-2 font-semibold">What we have learned about {shopper.data?.name}</h2>
            {aff.length === 0 ? (
              <p className="text-sm text-slate-600">
                Nothing yet. Respond to an offer to teach the system.
              </p>
            ) : (
              <div className="h-64" role="img" aria-label="Affinity by offer and tag">
                <ResponsiveContainer>
                  <BarChart data={aff} layout="vertical" margin={{ left: 40, right: 12 }}>
                    <CartesianGrid horizontal={false} strokeOpacity={0.2} />
                    <XAxis type="number" fontSize={11} />
                    <YAxis type="category" dataKey="key" fontSize={11} width={110} />
                    <Tooltip />
                    <Bar dataKey="v" fill="#6366f1" radius={3} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </section>
          <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-black/5">
            <h2 className="mb-2 font-semibold">Offer mix shown</h2>
            {mix.length === 0 ? (
              <p className="text-sm text-slate-600">No offers yet.</p>
            ) : (
              <ul className="space-y-1 text-sm">
                {mix.map((m) => (
                  <li key={m.name} className="flex justify-between">
                    <span>{titleCase(m.name)}</span>
                    <span className="tnum">{m.n}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </aside>
      </div>
    </div>
  )
}
