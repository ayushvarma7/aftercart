import { useQuery } from '@tanstack/react-query'
import { api } from '../../api/client'

const NAMES: Record<string, string> = {
  cart: 'Cart Boost',
  payment: 'Pay Perk',
  confirmation: 'Confirmation',
  order_status: 'Order status',
}
const LABEL: Record<string, string> = {
  accept: 'Accepted',
  ignore: 'Declined',
  dismiss: 'Dismissed',
  abandon: 'Left checkout',
}
const ORDER = ['cart', 'payment', 'confirmation', 'order_status']

/** The whole checkout session as the engine saw it: one decision per placement. */
export function FunnelView({ sessionId, refresh }: { sessionId: string; refresh?: unknown }) {
  const q = useQuery({
    queryKey: ['session', sessionId, refresh],
    queryFn: () => api.session(sessionId),
    retry: false,
  })
  if (!q.data) return null
  const byPl = ORDER.map((pl) => ({
    pl,
    ds: q.data.decisions.filter((d) => d.placement === pl),
  }))
  return (
    <section
      aria-label="Checkout funnel"
      data-testid="funnel-view"
      className="rounded-2xl p-5 shadow-sm ring-1 ring-black/10"
      style={{ background: 'var(--surface)' }}
    >
      <h2 className="mb-3 text-sm font-semibold uppercase tracking-widest opacity-90">
        This checkout, step by step
      </h2>
      <ol className="grid gap-2 sm:grid-cols-4">
        {byPl.map(({ pl, ds }) => (
          <li key={pl} className="rounded-xl p-3 ring-1 ring-black/10" data-placement={pl}>
            <p className="text-[11px] font-semibold uppercase tracking-wider opacity-80">
              {NAMES[pl]}
            </p>
            {ds.length === 0 ? (
              <p className="mt-1 text-sm opacity-70">Not reached</p>
            ) : (
              ds.map((d) => (
                <div key={d.decision_id} className="mt-1 text-sm">
                  <p className="font-medium leading-snug">{d.title ?? 'Nothing shown'}</p>
                  {d.title && (
                    <span className="mt-1 inline-block rounded-full bg-black/10 px-2 py-0.5 text-xs">
                      {d.outcome ? LABEL[d.outcome] : 'No response'}
                    </span>
                  )}
                </div>
              ))
            )}
          </li>
        ))}
      </ol>
    </section>
  )
}
