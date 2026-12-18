import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api/client'
import type { Outcome } from '../api/types'
import { ExplainPanel } from '../components/explain/ExplainPanel'
import { LearnDiff } from '../components/explain/LearnDiff'
import { OfferCard } from '../components/offer/OfferCard'
import { ErrorBoundary } from '../components/ErrorBoundary'
import { WEEKDAYS, hourLabel, money, titleCase } from '../lib/format'
import { buildDecideRequest, loadOrder, saveOrder } from '../lib/order'
import type { Round } from '../lib/order'
import { FunnelView } from '../components/placements/FunnelView'
import { StoreBar } from '../components/StoreBar'
import { storeStyle } from '../lib/theme'
import {
  DeliveryTimeline,
  GuestPrompt,
  OrderSummaryCard,
  ReceiptButton,
} from '../checkout/OrderDetails'
import { useSession } from '../stores/session'
import { useStore } from './Store'

export function Confirmation() {
  const { storeId = '', orderId = '' } = useParams()
  const store = useStore(storeId)
  const snap = useMemo(() => loadOrder(orderId), [orderId])
  const [rounds, setRounds] = useState<Round[]>(snap?.rounds ?? [])
  const [open, setOpen] = useState(false)
  const { state, dispatch, hour, weekday, travel } = useSession()
  const qc = useQueryClient()
  const offers = useQuery({ queryKey: ['offers'], queryFn: api.offers })

  useEffect(() => {
    if (snap) saveOrder(orderId, { ...snap, rounds })
  }, [rounds, snap, orderId])

  const latest = rounds[rounds.length - 1]

  const refresh = () => {
    for (const k of ['shoppers', 'offers', 'journey', 'summary'])
      void qc.invalidateQueries({ queryKey: [k] })
  }

  const decide = useMutation({
    mutationFn: async (p: { label: string; hour?: number }) => {
      if (!snap) throw new Error('order not found')
      const req = buildDecideRequest({
        shopperId: state.shopperId,
        storeId,
        items: snap.items,
        device: state.device,
        hour: p.hour ?? hour,
        weekday,
        travel: p.hour !== undefined ? true : travel,
        policy: state.policy,
        consent: state.consent,
        sessionId: snap.sessionId,
      })
      const res = await api.decideSafe(req)
      return { id: res.decision_id, label: p.label, req, res } satisfies Round
    },
    onSuccess: (r) => {
      setRounds((rs) => [...rs, r])
      setOpen(false)
      refresh()
    },
  })

  const respond = useMutation({
    mutationFn: async (o: Outcome) => {
      if (!latest) throw new Error('no decision')
      const fb = await api.feedback(latest.res.decision_id, o)
      return { o, fb }
    },
    onSuccess: async ({ o, fb }) => {
      setRounds((rs) =>
        rs.map((r, i) =>
          i === rs.length - 1
            ? { ...r, outcome: o, diff: (fb.diff as Round['diff']) ?? undefined }
            : r,
        ),
      )
      refresh()
      if (o === 'accept') {
        const flags = await api.flags()
        if (flags.offer_sequence) decide.mutate({ label: 'Second offer' })
      }
    },
  })

  if (!snap || !latest) {
    return (
      <div className="mx-auto max-w-xl p-10 text-center">
        <h1 className="text-2xl font-semibold">We can’t find that order</h1>
        <p className="mt-2 text-slate-600">
          Orders are kept in this browser tab only. Start from a store.
        </p>
        <Link to="/" className="mt-4 inline-block rounded-lg bg-slate-900 px-4 py-2 text-white">
          Back to stores
        </Link>
      </div>
    )
  }

  const answered = latest.outcome !== undefined
  return (
    <div style={storeStyle(store)} className="min-h-screen">
      <StoreBar name={store?.name ?? ''} storeId={storeId} />
      <div className="mx-auto max-w-3xl space-y-6 px-4 pb-28 pt-8 sm:px-6">
        <section
          aria-label="Order confirmation"
          className="rounded-2xl p-6 shadow-sm ring-1 ring-black/10"
          style={{ background: 'var(--surface)' }}
        >
          <div className="flex items-start gap-4">
            <span
              aria-hidden="true"
              className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full text-2xl font-bold text-white"
              style={{ background: '#16a34a' }}
            >
              ✓
            </span>
            <div>
              <h1 className="text-2xl font-extrabold">Order confirmed</h1>
              <p className="opacity-90">
                {store?.name ?? storeId} ·{' '}
                {snap.items.map((i) => `${i.qty} × ${i.name}`).join(', ')} ·{' '}
                <span className="tnum font-semibold">{money(snap.total)}</span>
                {snap.discount ? (
                  <span className="ml-2 font-semibold">
                    (Pay Perk saved {money(snap.discount)})
                  </span>
                ) : null}
              </p>
              <p className="mt-1 text-xs opacity-90 tnum">
                Order {orderId} · demo only, nothing was charged
              </p>
            </div>
          </div>
        </section>

        <section aria-label="Your offer" className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold uppercase tracking-widest opacity-90">
              {latest.label === 'Your order' ? 'One more thing for you' : latest.label}
            </h2>
            <span className="text-xs opacity-90 tnum">
              Decided for a {state.device === 'mobile' ? 'mobile' : state.device} shopper at{' '}
              {hourLabel(latest.req.client_time.local_hour)}{' '}
              {WEEKDAYS[latest.req.client_time.weekday]}
              {latest.req.client_time.time_travel ? ' (time travel)' : ''}
            </span>
          </div>
          <ErrorBoundary fallback={null} label="offer">
            <OfferCard
              res={latest.res}
              outcome={latest.outcome}
              busy={respond.isPending}
              onRespond={(o) => respond.mutate(o)}
            />
          </ErrorBoundary>
          {respond.isError && (
            <p role="alert" className="text-sm text-red-700">
              {(respond.error as Error).message}
            </p>
          )}

          <div
            className="rounded-2xl ring-1 ring-black/10"
            style={{ background: 'var(--surface)' }}
          >
            <button
              type="button"
              data-testid="why-toggle"
              aria-expanded={open}
              aria-controls="why-panel"
              onClick={() => setOpen((o) => !o)}
              className="flex w-full items-center justify-between rounded-2xl px-5 py-3 text-left font-semibold"
            >
              <span>Why this offer?</span>
              <span aria-hidden="true">{open ? '▾' : '▸'}</span>
            </button>
            {open && (
              <div id="why-panel">
                <ExplainPanel res={latest.res} req={latest.req} />
              </div>
            )}
          </div>
        </section>

        <OrderSummaryCard snap={snap} orderId={orderId} />
        <DeliveryTimeline snap={snap} />
        {snap.checkout?.guest && <GuestPrompt email={snap.checkout.email} />}

        {snap.sessionId && (
          <FunnelView sessionId={snap.sessionId} refresh={rounds.map((r) => r.outcome).join()} />
        )}

        {answered && latest.diff && (
          <LearnDiff diff={latest.diff} offers={offers.data ?? []} req={latest.req} />
        )}

        {answered && (
          <section aria-label="Replay" className="flex flex-wrap gap-3">
            <button
              type="button"
              data-testid="replay-same"
              disabled={decide.isPending}
              onClick={() => decide.mutate({ label: 'Same order again' })}
              className="rounded-xl px-4 py-2.5 font-semibold shadow disabled:opacity-60"
              style={{ background: 'var(--ink)', color: 'var(--bg)' }}
            >
              Place the same order again
            </button>
            <button
              type="button"
              data-testid="replay-9am"
              disabled={decide.isPending}
              onClick={() => {
                dispatch({ type: 'clock', clock: { mode: 'travel', hour: 9 } })
                decide.mutate({ label: 'Replay at 09:00', hour: 9 })
              }}
              className="rounded-xl border border-current/30 px-4 py-2.5 font-semibold disabled:opacity-60"
            >
              Change the time to 09:00 and replay
            </button>
            <Link
              to={`/s/${storeId}`}
              className="rounded-xl border border-current/30 px-4 py-2.5 font-semibold"
            >
              Keep shopping
            </Link>
            <ReceiptButton snap={snap} orderId={orderId} storeName={store?.name ?? storeId} />
            <Link
              to={`/s/${storeId}/orders/${orderId}`}
              data-testid="track-order"
              className="rounded-xl border border-current/30 px-4 py-2.5 font-semibold"
            >
              Track your order
            </Link>
            <Link to="/journey" className="rounded-xl px-4 py-2.5 font-semibold underline">
              See my journey
            </Link>
          </section>
        )}
        {decide.isError && (
          <p role="alert" className="text-sm text-red-700">
            {(decide.error as Error).message}
          </p>
        )}

        {rounds.length > 1 && (
          <section aria-label="Earlier rounds">
            <h2 className="mb-2 text-sm font-semibold uppercase tracking-widest opacity-90">
              This order, so far
            </h2>
            <ol className="space-y-2">
              {rounds.slice(0, -1).map((r) => (
                <li
                  key={r.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl px-4 py-2.5 text-sm ring-1 ring-black/10"
                  style={{ background: 'var(--surface)' }}
                >
                  <span>{r.label}</span>
                  <span className="opacity-90">{r.res.offer ? r.res.offer.title : 'no offer'}</span>
                  <span className="rounded-full bg-black/10 px-2 py-0.5 text-xs">
                    {r.outcome
                      ? titleCase(r.outcome === 'ignore' ? 'declined' : r.outcome)
                      : 'no response'}
                  </span>
                </li>
              ))}
            </ol>
          </section>
        )}
      </div>
    </div>
  )
}
