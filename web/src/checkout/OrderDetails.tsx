import { useEffect, useRef, useState } from 'react'
import { dateLabel, addDays } from '../config/commerce'
import { money } from '../lib/format'
import type { OrderSnapshot } from '../lib/order'
import { Row } from './Summary'

const card = 'rounded-2xl p-5 shadow-sm ring-1 ring-black/10'

export function OrderSummaryCard({ snap, orderId }: { snap: OrderSnapshot; orderId: string }) {
  const c = snap.checkout
  if (!c) return null
  const digital = c.vertical === 'ticketing' || c.vertical === 'travel'
  return (
    <section aria-label="Order details" className={card} style={{ background: 'var(--surface)' }}>
      <h2 className="mb-3 font-semibold">Order summary</h2>
      <ul className="mb-3 divide-y divide-current/10">
        {snap.items.map((i) => (
          <li key={i.product_id} className="flex justify-between gap-3 py-2 text-sm">
            <span>
              {i.qty} × {i.name}
            </span>
            <span className="tnum">{money(i.price * i.qty)}</span>
          </li>
        ))}
      </ul>
      <dl className="space-y-1.5 border-t border-current/10 pt-3">
        <Row label="Subtotal" value={money(c.subtotal)} />
        {c.promoDiscount > 0 && (
          <Row label={`Promo ${c.promoCode ?? ''}`} value={`−${money(c.promoDiscount)}`} />
        )}
        {(snap.discount ?? 0) > 0 && (
          <Row label="Pay Perk discount" value={`−${money(snap.discount ?? 0)}`} />
        )}
        <Row label="Delivery" value={c.shipping === 0 ? 'Free' : money(c.shipping)} />
        <Row label="Estimated tax" value={money(c.tax)} />
        <Row label="Total" value={money(snap.total)} strong testId="order-total" />
      </dl>
      <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
        <div>
          <dt className="font-semibold">{digital ? 'Billing address' : 'Ships to'}</dt>
          <dd>
            {c.name}
            <br />
            {c.address}
          </dd>
        </div>
        <div>
          <dt className="font-semibold">Delivery</dt>
          <dd>
            {c.deliveryLabel}
            <br />
            {c.deliveryDetail}
          </dd>
        </div>
        <div>
          <dt className="font-semibold">Payment</dt>
          <dd>Card ending {c.cardLast4} (demo)</dd>
        </div>
        {c.eventDate && (
          <div data-testid="vertical-detail">
            <dt className="font-semibold">Event</dt>
            <dd>
              {dateLabel(new Date(c.eventDate))}, doors 7:00 pm
              <br />
              {c.extra}
            </dd>
          </div>
        )}
        {c.trip && (
          <div data-testid="vertical-detail">
            <dt className="font-semibold">Trip</dt>
            <dd>
              {dateLabel(new Date(c.trip.depart))} to {dateLabel(new Date(c.trip.back))}
              <br />
              Traveler: {c.extra}
            </dd>
          </div>
        )}
        {c.vertical === 'food' && (
          <div data-testid="vertical-detail">
            <dt className="font-semibold">Delivery slot</dt>
            <dd>
              {c.deliveryLabel}
              {c.extra ? (
                <>
                  <br />
                  Note: {c.extra}
                </>
              ) : null}
            </dd>
          </div>
        )}
      </dl>
      <p className="mt-3 text-xs opacity-80 tnum">Order {orderId}</p>
    </section>
  )
}

export function DeliveryTimeline({ snap }: { snap: OrderSnapshot }) {
  const c = snap.checkout
  if (!c) return null
  const arrive = new Date(c.arrives)
  const stages =
    c.vertical === 'ticketing' || c.vertical === 'travel'
      ? [
          ['Order placed', 'Today'],
          ['Tickets ready', c.deliveryLabel],
          [
            c.vertical === 'travel' ? 'Departure' : 'Event day',
            dateLabel(new Date(c.eventDate ?? c.trip?.depart ?? c.arrives)),
          ],
        ]
      : [
          ['Order placed', 'Today'],
          ['Packed', dateLabel(addDays(1))],
          ['Delivered', `by ${dateLabel(arrive)}`],
        ]
  return (
    <section
      aria-label="Estimated delivery"
      className={card}
      style={{ background: 'var(--surface)' }}
    >
      <h2 className="mb-3 font-semibold">Estimated delivery</h2>
      <ol className="grid gap-3 sm:grid-cols-3" data-testid="delivery-timeline">
        {stages.map(([a, b], i) => (
          <li key={a} className="text-sm">
            <span
              aria-hidden="true"
              className={`mb-1 flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold ${i === 0 ? 'bg-emerald-600 text-white' : 'bg-black/10'}`}
            >
              {i === 0 ? '✓' : i + 1}
            </span>
            <p className="font-semibold">{a}</p>
            <p className="opacity-85">{b}</p>
          </li>
        ))}
      </ol>
    </section>
  )
}

export function GuestPrompt({ email }: { email: string }) {
  const [done, setDone] = useState(false)
  return (
    <section
      aria-label="Create an account"
      className={card}
      style={{ background: 'var(--surface)' }}
    >
      {done ? (
        <p role="status" className="text-sm font-semibold">
          Demo account created for {email}. Nothing was stored.
        </p>
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-semibold">Save your details for next time</h2>
            <p className="text-sm opacity-90">
              Create an account with {email} to track orders and check out faster (demo).
            </p>
          </div>
          <button
            type="button"
            data-testid="create-account"
            onClick={() => setDone(true)}
            className="rounded-xl px-4 py-2.5 font-semibold ring-1 ring-current/40"
          >
            Create account
          </button>
        </div>
      )}
    </section>
  )
}

export function ReceiptButton({
  snap,
  orderId,
  storeName,
}: {
  snap: OrderSnapshot
  orderId: string
  storeName: string
}) {
  const [open, setOpen] = useState(false)
  const close = useRef<HTMLButtonElement>(null)
  const opener = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (!open) return
    close.current?.focus()
    const k = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', k)
    return () => window.removeEventListener('keydown', k)
  }, [open])
  const c = snap.checkout
  if (!c) return null
  return (
    <>
      <button
        ref={opener}
        type="button"
        data-testid="receipt-open"
        onClick={() => setOpen(true)}
        className="rounded-xl border border-current/30 px-4 py-2.5 font-semibold"
      >
        View receipt email
      </button>
      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Receipt email preview"
            className="max-h-[90vh] w-full max-w-lg overflow-auto rounded-2xl bg-white p-6 text-slate-900 shadow-2xl"
          >
            <p className="text-xs text-slate-600">
              To: {c.email} · Subject: Your {storeName} receipt (demo)
            </p>
            <h2 className="mt-3 text-xl font-bold">
              Thanks for your order, {c.name.split(' ')[0]}
            </h2>
            <p className="text-sm text-slate-600 tnum">Order {orderId}</p>
            <ul className="mt-3 divide-y divide-slate-200 text-sm">
              {snap.items.map((i) => (
                <li key={i.product_id} className="flex justify-between py-1.5">
                  <span>
                    {i.qty} × {i.name}
                  </span>
                  <span className="tnum">{money(i.price * i.qty)}</span>
                </li>
              ))}
            </ul>
            <p className="mt-3 flex justify-between font-bold">
              <span>Total paid</span>
              <span className="tnum">{money(snap.total)}</span>
            </p>
            <p className="mt-2 text-xs text-slate-600">
              {c.deliveryLabel}: {c.deliveryDetail}. Card ending {c.cardLast4}. This is a preview,
              no email was sent.
            </p>
            <button
              ref={close}
              type="button"
              onClick={() => {
                setOpen(false)
                opener.current?.focus()
              }}
              className="mt-4 rounded-xl bg-slate-900 px-4 py-2.5 font-semibold text-white"
            >
              Close
            </button>
          </div>
        </div>
      )}
    </>
  )
}
