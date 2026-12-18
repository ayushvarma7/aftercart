import { Link, useParams } from 'react-router-dom'
import { CartLines } from '../checkout/CartLines'
import { Summary } from '../checkout/Summary'
import { computeTotals } from '../checkout/totals'
import { CartBoost } from '../components/placements/CartBoost'
import { ErrorBoundary } from '../components/ErrorBoundary'
import { StoreBar } from '../components/StoreBar'
import { storeStyle } from '../lib/theme'
import { cartCount, useSession } from '../stores/session'
import { useStore } from './Store'

/** Full cart page: lines, saved for later, promo code, Cart Boost inline, live summary. */
export function Cart() {
  const { storeId = '' } = useParams()
  const store = useStore(storeId)
  const { state } = useSession()
  const items = state.carts[storeId] ?? []
  const totals = computeTotals({
    items,
    vertical: store?.vertical,
    promoCode: state.promo?.[storeId],
  })
  return (
    <div style={storeStyle(store)} className="min-h-screen">
      <StoreBar name={store?.name ?? ''} storeId={storeId} step="Your cart" />
      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        <Link to={`/s/${storeId}`} className="text-sm opacity-90 hover:opacity-100">
          ← Keep shopping
        </Link>
        <h1 className="mb-6 mt-2 text-3xl font-extrabold">
          Your cart <span className="text-xl font-semibold opacity-90">({cartCount(items)})</span>
        </h1>
        <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
          <div className="space-y-4">
            <section
              className="rounded-2xl p-5 shadow-sm ring-1 ring-black/10"
              style={{ background: 'var(--surface)' }}
              aria-label="Cart contents"
            >
              <CartLines storeId={storeId} vertical={store?.vertical} />
            </section>
            <ErrorBoundary fallback={null} label="cart boost">
              <div
                className="rounded-2xl ring-1 ring-black/10"
                style={{ background: 'var(--surface)' }}
              >
                <CartBoost storeId={storeId} items={items} open />
              </div>
            </ErrorBoundary>
          </div>
          <div className="space-y-3">
            <Summary items={items} totals={totals} showItems={false} />
            {items.length > 0 ? (
              <Link
                to={`/s/${storeId}/checkout`}
                className="block rounded-xl py-3.5 text-center text-lg font-bold text-white shadow-lg"
                style={{
                  background:
                    'linear-gradient(rgba(0,0,0,.3), rgba(0,0,0,.3)), linear-gradient(var(--accent), var(--accent))',
                }}
              >
                Go to checkout
              </Link>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  )
}
