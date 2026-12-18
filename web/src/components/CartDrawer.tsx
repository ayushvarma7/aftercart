import { Link } from 'react-router-dom'
import { CartLines } from '../checkout/CartLines'
import { computeTotals } from '../checkout/totals'
import { CartBoost } from './placements/CartBoost'
import { ErrorBoundary } from './ErrorBoundary'
import { money } from '../lib/format'
import { cartCount, useSession } from '../stores/session'

export function CartDrawer({
  storeId,
  open,
  onClose,
  vertical,
}: {
  storeId: string
  open: boolean
  onClose: () => void
  vertical?: string
}) {
  const { state } = useSession()
  const items = state.carts[storeId] ?? []
  const t = computeTotals({ items, vertical, promoCode: state.promo?.[storeId] })
  const sub = t.subtotal - t.promoDiscount
  if (!open) return null
  return (
    <div className="fixed inset-0 z-40" role="dialog" aria-modal="true" aria-label="Shopping cart">
      <button
        type="button"
        aria-label="Close cart"
        className="absolute inset-0 bg-black/40"
        onClick={onClose}
      />
      <aside
        className="absolute right-0 top-0 flex h-full w-full max-w-md flex-col shadow-2xl"
        style={{ background: 'var(--surface)', color: 'var(--ink)' }}
      >
        <div className="flex items-center justify-between border-b border-current/10 p-4">
          <h2 className="text-lg font-semibold">Your cart ({cartCount(items)})</h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded px-2 py-1 hover:bg-black/5"
            aria-label="Close"
          >
            ✕
          </button>
        </div>
        <div className="flex-1 overflow-auto px-4 pb-2">
          <CartLines storeId={storeId} vertical={vertical} />
        </div>
        <ErrorBoundary fallback={null} label="cart boost">
          <CartBoost storeId={storeId} items={items} open={open} />
        </ErrorBoundary>
        <div className="border-t border-current/10 p-4">
          <div className="mb-3 flex justify-between text-lg font-semibold">
            <span>Subtotal</span>
            <span className="tnum">{money(sub)}</span>
          </div>
          {items.length > 0 ? (
            <Link
              to={`/s/${storeId}/cart`}
              onClick={onClose}
              className="mb-2 block rounded-xl border border-current/25 py-2 text-center text-sm font-semibold"
            >
              View full cart
            </Link>
          ) : null}
          {items.length > 0 ? (
            <Link
              to={`/s/${storeId}/checkout`}
              onClick={onClose}
              className="block rounded-xl py-3 text-center font-semibold"
              style={{
                background:
                  'linear-gradient(rgba(0,0,0,.3), rgba(0,0,0,.3)), linear-gradient(var(--accent), var(--accent))',
                color: '#fff',
              }}
            >
              Go to checkout
            </Link>
          ) : (
            <button
              type="button"
              disabled
              className="block w-full rounded-xl bg-black/10 py-3 font-semibold opacity-90"
            >
              Go to checkout
            </button>
          )}
        </div>
      </aside>
    </div>
  )
}
