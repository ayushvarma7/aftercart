import { Link } from 'react-router-dom'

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
    <div
      className="sticky top-0 z-30 border-b backdrop-blur"
      style={{
        background: 'color-mix(in srgb, var(--surface) 92%, transparent)',
        borderColor: 'color-mix(in srgb, var(--ink) 12%, transparent)',
        color: 'var(--ink)',
      }}
    >
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
        <Link
          to={`/s/${storeId}`}
          className="flex items-center gap-2 text-lg font-extrabold tracking-tight"
        >
          <span
            aria-hidden="true"
            className="inline-block h-6 w-6 rounded-md"
            style={{ background: 'linear-gradient(135deg, var(--accent), var(--accent2))' }}
          />
          {name}
        </Link>
        <div className="flex items-center gap-4 text-sm">
          {step && <span className="hidden opacity-90 sm:inline">{step}</span>}
          <Link to="/" className="hidden opacity-90 hover:opacity-100 sm:inline">
            All stores
          </Link>
          {cart && (
            <button
              type="button"
              data-testid="open-cart"
              onClick={cart.onOpen}
              className="inline-flex items-center gap-2 rounded-full px-4 py-2 font-semibold"
              style={{ background: 'var(--ink)', color: 'var(--bg)' }}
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
        </div>
      </div>
    </div>
  )
}
