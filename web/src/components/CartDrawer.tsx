import { Link } from 'react-router-dom'
import { CartBoost } from './placements/CartBoost'
import { ErrorBoundary } from './ErrorBoundary'
import { money } from '../lib/format'
import { cartCount, cartTotal, useSession } from '../stores/session'

export function CartDrawer({
  storeId,
  open,
  onClose,
}: {
  storeId: string
  open: boolean
  onClose: () => void
}) {
  const { state, dispatch } = useSession()
  const items = state.carts[storeId] ?? []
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
        <ul className="flex-1 divide-y divide-current/10 overflow-auto px-4">
          {items.length === 0 && (
            <li className="py-10 text-center opacity-90">Your cart is empty.</li>
          )}
          {items.map((i) => (
            <li key={i.product_id} className="flex items-center justify-between gap-3 py-3">
              <div>
                <div className="font-medium">{i.name}</div>
                <div className="text-sm opacity-90 tnum">{money(i.price)}</div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  aria-label={`Decrease ${i.name}`}
                  className="h-8 w-8 rounded-full border border-current/20"
                  onClick={() =>
                    dispatch({
                      type: 'qty',
                      store: storeId,
                      product_id: i.product_id,
                      qty: i.qty - 1,
                    })
                  }
                >
                  −
                </button>
                <span className="w-5 text-center tnum" aria-live="polite">
                  {i.qty}
                </span>
                <button
                  type="button"
                  aria-label={`Increase ${i.name}`}
                  className="h-8 w-8 rounded-full border border-current/20"
                  onClick={() =>
                    dispatch({
                      type: 'qty',
                      store: storeId,
                      product_id: i.product_id,
                      qty: i.qty + 1,
                    })
                  }
                >
                  +
                </button>
              </div>
            </li>
          ))}
        </ul>
        <ErrorBoundary fallback={null} label="cart boost">
          <CartBoost storeId={storeId} items={items} open={open} />
        </ErrorBoundary>
        <div className="border-t border-current/10 p-4">
          <div className="mb-3 flex justify-between text-lg font-semibold">
            <span>Total</span>
            <span className="tnum">{money(cartTotal(items))}</span>
          </div>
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
