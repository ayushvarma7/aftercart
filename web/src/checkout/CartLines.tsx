import { useState } from 'react'
import type { FormEvent } from 'react'
import type { CartItem } from '../api/types'
import { FREE_SHIPPING_THRESHOLD, PROMOS, deliveryFor } from '../config/commerce'
import { money } from '../lib/format'
import { useSession } from '../stores/session'
import { computeTotals, promoError } from './totals'

const ghost = 'rounded-full border border-current/25 px-3 py-1 text-xs font-medium hover:bg-black/5'

/** Free-shipping progress, shown for stores that ship physical goods. */
export function ShippingBar({ subtotal, vertical }: { subtotal: number; vertical?: string }) {
  if (!deliveryFor(vertical)[0]?.freeOverThreshold) return null
  const left = Math.max(0, FREE_SHIPPING_THRESHOLD - subtotal)
  const pct = Math.min(100, (subtotal / FREE_SHIPPING_THRESHOLD) * 100)
  return (
    <div data-testid="shipping-bar" className="text-sm">
      <p>
        {left > 0 ? (
          <>
            Add <strong className="tnum">{money(left)}</strong> more for free shipping
          </>
        ) : (
          <strong>You have free shipping</strong>
        )}
      </p>
      <div
        role="progressbar"
        aria-label="Progress to free shipping"
        aria-valuemin={0}
        aria-valuemax={FREE_SHIPPING_THRESHOLD}
        aria-valuenow={Math.min(subtotal, FREE_SHIPPING_THRESHOLD)}
        className="mt-1.5 h-2 overflow-hidden rounded-full bg-black/10"
      >
        <div
          className="h-full rounded-full transition-all duration-300"
          style={{ width: `${pct}%`, background: 'var(--accent)' }}
        />
      </div>
    </div>
  )
}

export function PromoField({ storeId }: { storeId: string }) {
  const { state, dispatch } = useSession()
  const items = state.carts[storeId] ?? []
  const applied = state.promo?.[storeId] ?? null
  const [code, setCode] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const subtotal = items.reduce((a, i) => a + i.price * i.qty, 0)

  function apply(e: FormEvent) {
    e.preventDefault()
    const bad = promoError(code, subtotal)
    if (bad) return setErr(bad)
    setErr(null)
    dispatch({ type: 'promo', store: storeId, code: code.trim().toUpperCase() })
    setCode('')
  }

  if (applied) {
    const p = PROMOS.find((x) => x.code === applied)
    return (
      <div className="flex items-center justify-between rounded-lg bg-black/5 px-3 py-2 text-sm">
        <span data-testid="promo-applied">
          <strong>{applied}</strong> applied{p ? `: ${p.label}` : ''}
        </span>
        <button
          type="button"
          className="underline"
          onClick={() => dispatch({ type: 'promo', store: storeId, code: null })}
        >
          Remove
        </button>
      </div>
    )
  }
  return (
    <form onSubmit={apply} className="text-sm" noValidate>
      <label htmlFor={`promo-${storeId}`} className="font-medium">
        Promo code
      </label>
      <div className="mt-1 flex gap-2">
        <input
          id={`promo-${storeId}`}
          value={code}
          onChange={(e) => setCode(e.target.value)}
          aria-invalid={err ? true : undefined}
          aria-describedby={err ? `promo-err-${storeId}` : undefined}
          autoComplete="off"
          placeholder="Try WELCOME10"
          className="min-w-0 flex-1 rounded-lg border border-current/25 bg-transparent px-3 py-2"
        />
        <button type="submit" className={`${ghost} px-4 text-sm`}>
          Apply
        </button>
      </div>
      {err && (
        <p id={`promo-err-${storeId}`} role="alert" className="mt-1 text-red-700">
          {err}
        </p>
      )}
    </form>
  )
}

export function CartLines({ storeId, vertical }: { storeId: string; vertical?: string }) {
  const { state, dispatch } = useSession()
  const items = state.carts[storeId] ?? []
  const saved = state.saved?.[storeId] ?? []
  const [removed, setRemoved] = useState<CartItem | null>(null)
  const set = (i: CartItem, qty: number) =>
    dispatch({ type: 'qty', store: storeId, product_id: i.product_id, qty })
  const subtotal = computeTotals({ items }).subtotal

  return (
    <div className="space-y-4">
      <ShippingBar subtotal={subtotal} vertical={vertical} />
      <ul className="divide-y divide-current/10" aria-label="Cart items">
        {items.length === 0 && <li className="py-8 text-center opacity-90">Your cart is empty.</li>}
        {items.map((i) => (
          <li key={i.product_id} className="py-3" data-testid={`line-${i.product_id}`}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="font-medium">{i.name}</div>
                <div className="text-sm opacity-90 tnum">{money(i.price)} each</div>
              </div>
              <div className="tnum font-semibold">{money(i.price * i.qty)}</div>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <div
                className="flex items-center gap-1"
                role="group"
                aria-label={`Quantity of ${i.name}`}
              >
                <button
                  type="button"
                  aria-label={`Decrease ${i.name}`}
                  className="h-8 w-8 rounded-full border border-current/25"
                  onClick={() => set(i, i.qty - 1)}
                  disabled={i.qty <= 1}
                >
                  −
                </button>
                <span className="w-6 text-center tnum" aria-live="polite">
                  {i.qty}
                </span>
                <button
                  type="button"
                  aria-label={`Increase ${i.name}`}
                  className="h-8 w-8 rounded-full border border-current/25"
                  onClick={() => set(i, i.qty + 1)}
                >
                  +
                </button>
              </div>
              <button
                type="button"
                className={ghost}
                onClick={() => {
                  setRemoved(i)
                  set(i, 0)
                }}
              >
                Remove<span className="sr-only"> {i.name}</span>
              </button>
              {!i.product_id.startsWith('addon:') && (
                <button
                  type="button"
                  className={ghost}
                  onClick={() =>
                    dispatch({ type: 'save', store: storeId, product_id: i.product_id })
                  }
                >
                  Save for later<span className="sr-only"> {i.name}</span>
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
      {removed && (
        <div
          role="status"
          data-testid="undo-toast"
          className="flex items-center justify-between rounded-lg bg-black/80 px-3 py-2 text-sm text-white"
        >
          <span>Removed {removed.name}.</span>
          <button
            type="button"
            className="font-semibold underline"
            onClick={() => {
              dispatch({ type: 'restore', store: storeId, item: removed })
              setRemoved(null)
            }}
          >
            Undo
          </button>
        </div>
      )}
      {saved.length > 0 && (
        <section aria-label="Saved for later">
          <h3 className="mb-1 text-sm font-semibold">Saved for later ({saved.length})</h3>
          <ul className="divide-y divide-current/10 text-sm">
            {saved.map((i) => (
              <li key={i.product_id} className="flex items-center justify-between gap-2 py-2">
                <span>
                  {i.name} <span className="tnum opacity-90">{money(i.price)}</span>
                </span>
                <button
                  type="button"
                  className={ghost}
                  onClick={() =>
                    dispatch({ type: 'unsave', store: storeId, product_id: i.product_id })
                  }
                >
                  Move to cart<span className="sr-only">: {i.name}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      {items.length > 0 && <PromoField storeId={storeId} />}
    </div>
  )
}
