import { Link } from 'react-router-dom'
import { Chrome, wordmarkCls } from './Chrome'

/** Storefront top bar: the shopper-facing chrome, themed by the store's CSS variables. */
export function StoreBar({
  name,
  storeId,
  cart,
  step,
}: {
  name: string
  storeId: string
  cart?: { count: number; onOpen: () => void }
  step?: string
}) {
  return (
    <Chrome
      tone="store"
      brand={
        <Link to={`/s/${storeId}`} className="flex items-center gap-2.5">
          <span
            aria-hidden="true"
            className="inline-block h-7 w-7 rounded-lg"
            style={{ background: 'linear-gradient(135deg, var(--accent), var(--accent2))' }}
          />
          <span className={wordmarkCls}>{name}</span>
        </Link>
      }
      actions={
        <>
          {step && <span className="hidden text-sm text-muted sm:inline">{step}</span>}
          <Link
            to="/"
            className="hidden h-9 items-center rounded-lg px-3 text-sm font-medium text-muted transition hover:bg-sunken hover:text-ink sm:inline-flex"
          >
            All stores
          </Link>
          {cart && (
            <button
              type="button"
              data-testid="open-cart"
              onClick={cart.onOpen}
              className="inline-flex h-9 items-center gap-2 rounded-lg px-4 text-sm font-semibold"
              style={{ background: 'var(--accent)', color: '#fff' }}
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="M3 4h2l2.4 11h10.2L20 7H6.2"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                <circle cx="9" cy="19" r="1.5" fill="currentColor" />
                <circle cx="17" cy="19" r="1.5" fill="currentColor" />
              </svg>
              Cart · <span className="tnum">{cart.count}</span>
            </button>
          )}
        </>
      }
    />
  )
}
