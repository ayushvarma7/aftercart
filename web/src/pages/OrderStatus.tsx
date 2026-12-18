import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api/client'
import type { DecideResponse, Outcome } from '../api/types'
import { OfferCard } from '../components/offer/OfferCard'
import { ErrorBoundary } from '../components/ErrorBoundary'
import { FunnelView } from '../components/placements/FunnelView'
import { StoreBar } from '../components/StoreBar'
import { buildDecideRequest, loadOrder } from '../lib/order'
import { money } from '../lib/format'
import { storeStyle } from '../lib/theme'
import { DeliveryTimeline, OrderSummaryCard } from '../checkout/OrderDetails'
import { useSession } from '../stores/session'
import { useStore } from './Store'

const STAGES = [
  { label: 'Order placed', note: 'We have your order.' },
  { label: 'Packed', note: 'Being packed at the warehouse (pretend).' },
  { label: 'Shipped', note: 'On its way to you (pretend).' },
  { label: 'Delivered', note: 'Estimated tomorrow by 6 pm (pretend).' },
]

export function OrderStatus() {
  const { storeId = '', orderId = '' } = useParams()
  const store = useStore(storeId)
  const snap = useMemo(() => loadOrder(orderId), [orderId])
  const { state, hour, weekday, travel } = useSession()
  const qc = useQueryClient()
  const [outcome, setOutcome] = useState<Outcome | undefined>()

  const decision = useQuery<DecideResponse>({
    queryKey: ['orderstatus', orderId],
    enabled: !!snap?.sessionId,
    staleTime: Infinity,
    gcTime: Infinity,
    retry: false,
    queryFn: () =>
      api.decideSafe(
        buildDecideRequest({
          shopperId: state.shopperId,
          storeId,
          items: snap!.items.filter((i) => !i.product_id.startsWith('addon:')),
          device: state.device,
          hour,
          weekday,
          travel,
          policy: state.policy,
          consent: state.consent,
          placement: 'order_status',
          sessionId: snap!.sessionId,
        }),
      ),
  })
  const respond = useMutation({
    mutationFn: (o: Outcome) => api.feedback(decision.data!.decision_id, o),
    onSuccess: (_r, o) => {
      setOutcome(o)
      void qc.invalidateQueries({ queryKey: ['session'] })
    },
  })

  if (!snap) {
    return (
      <div className="mx-auto max-w-xl p-10 text-center">
        <h1 className="text-2xl font-semibold">We can’t find that order</h1>
        <Link to="/" className="mt-4 inline-block rounded-lg bg-slate-900 px-4 py-2 text-white">
          Back to stores
        </Link>
      </div>
    )
  }
  const stage = 1
  return (
    <div style={storeStyle(store)} className="min-h-screen">
      <StoreBar name={store?.name ?? ''} storeId={storeId} step="Order status" />
      <div className="mx-auto max-w-3xl space-y-6 px-4 pb-28 pt-8 sm:px-6">
        <section
          aria-label="Order status"
          className="rounded-2xl p-6 shadow-sm ring-1 ring-black/10"
          style={{ background: 'var(--surface)' }}
        >
          <h1 className="text-2xl font-extrabold">Order status</h1>
          <p className="mt-1 text-sm opacity-90 tnum">
            Order {orderId} · {snap.items.map((i) => `${i.qty} × ${i.name}`).join(', ')} ·{' '}
            {money(snap.total)} · demo only
          </p>
          <ol className="mt-5 grid gap-3 sm:grid-cols-4" data-testid="timeline">
            {STAGES.map((s, i) => (
              <li key={s.label} className="text-sm" aria-current={i === stage ? 'step' : undefined}>
                <span
                  aria-hidden="true"
                  className={`mb-2 flex h-7 w-7 items-center justify-center rounded-full text-xs font-bold ${
                    i <= stage ? 'bg-emerald-600 text-white' : 'bg-black/10'
                  }`}
                >
                  {i <= stage ? '✓' : i + 1}
                </span>
                <p className="font-semibold">{s.label}</p>
                <p className="opacity-80">{s.note}</p>
              </li>
            ))}
          </ol>
        </section>

        <DeliveryTimeline snap={snap} />
        <OrderSummaryCard snap={snap} orderId={orderId} />

        {decision.data && (
          <section aria-label="While you wait" className="space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-widest opacity-90">
              While you wait
            </h2>
            <ErrorBoundary fallback={null} label="offer">
              <OfferCard
                res={decision.data}
                outcome={outcome}
                busy={respond.isPending}
                onRespond={(o) => respond.mutate(o)}
              />
            </ErrorBoundary>
          </section>
        )}

        {snap.sessionId && (
          <FunnelView
            sessionId={snap.sessionId}
            refresh={`${decision.data?.decision_id}${outcome}`}
          />
        )}

        <Link
          to={`/s/${storeId}/confirmation/${orderId}`}
          className="inline-block rounded-xl border border-current/30 px-4 py-2.5 font-semibold"
        >
          Back to confirmation
        </Link>
      </div>
    </div>
  )
}
