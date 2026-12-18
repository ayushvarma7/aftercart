import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api/client'
import { CartDrawer } from '../components/CartDrawer'
import { ProductArt } from '../components/ProductArt'
import { money, titleCase } from '../lib/format'
import { storeStyle } from '../lib/theme'
import { cartCount, useSession } from '../stores/session'

export function useStore(storeId: string | undefined) {
  const stores = useQuery({ queryKey: ['stores'], queryFn: api.stores })
  return stores.data?.find((s) => s.id === storeId)
}

export function Store() {
  const { storeId = '' } = useParams()
  const store = useStore(storeId)
  const products = useQuery({
    queryKey: ['products', storeId],
    queryFn: () => api.products(storeId),
    enabled: !!storeId,
  })
  const { state, dispatch } = useSession()
  const [open, setOpen] = useState(false)
  const [filter, setFilter] = useState<string>('all')
  const items = state.carts[storeId] ?? []
  const cats = Array.from(new Set((products.data ?? []).map((p) => p.category)))
  const shown = (products.data ?? []).filter((p) => filter === 'all' || p.category === filter)
  if (!store) return <div className="p-10 text-center text-slate-600">Loading store…</div>
  return (
    <div data-testid="store-root" style={storeStyle(store)} className="min-h-[80vh]">
      <div
        className="border-b border-current/10 px-4 py-8 sm:px-6"
        style={{
          background:
            'linear-gradient(rgba(0,0,0,.32), rgba(0,0,0,.32)), linear-gradient(135deg, var(--accent), var(--accent2))',
          color: '#fff',
        }}
      >
        <div className="mx-auto flex max-w-5xl items-end justify-between gap-4">
          <div>
            <Link to="/" className="text-sm opacity-80 hover:opacity-100">
              ← All stores
            </Link>
            <h1 className="mt-2 text-4xl font-extrabold tracking-tight">{store.name}</h1>
            <p className="opacity-90">{store.tagline}</p>
          </div>
          <button
            type="button"
            data-testid="open-cart"
            onClick={() => setOpen(true)}
            className="rounded-full px-5 py-2.5 font-semibold shadow-lg"
            style={{ background: 'var(--surface)', color: 'var(--ink)' }}
          >
            Cart · <span className="tnum">{cartCount(items)}</span>
          </button>
        </div>
      </div>
      <div className="mx-auto max-w-5xl px-4 py-6 sm:px-6">
        <div className="mb-5 flex flex-wrap gap-2" role="group" aria-label="Filter by category">
          {['all', ...cats].map((c) => (
            <button
              key={c}
              type="button"
              aria-pressed={filter === c}
              onClick={() => setFilter(c)}
              className="rounded-full border px-3 py-1 text-sm"
              style={
                filter === c
                  ? { background: 'var(--ink)', color: 'var(--bg)', borderColor: 'var(--ink)' }
                  : { borderColor: 'color-mix(in srgb, var(--ink) 25%, transparent)' }
              }
            >
              {c === 'all' ? 'All' : titleCase(c)}
            </button>
          ))}
        </div>
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {shown.map((p) => (
            <li
              key={p.product_id}
              className="overflow-hidden rounded-2xl shadow-sm ring-1 ring-black/10"
              style={{ background: 'var(--surface)' }}
            >
              <ProductArt id={p.product_id} category={p.category} className="h-36 object-cover" />
              <div className="p-4">
                <div className="text-xs uppercase tracking-wide opacity-90">
                  {titleCase(p.category)}
                </div>
                <h2 className="font-semibold">{p.name}</h2>
                <div className="mt-3 flex items-center justify-between">
                  <span className="text-lg font-bold tnum">{money(p.price)}</span>
                  <button
                    type="button"
                    data-testid={`add-${p.product_id}`}
                    aria-label={`Add ${p.name} to cart`}
                    onClick={() => {
                      dispatch({
                        type: 'add',
                        store: storeId,
                        item: {
                          product_id: p.product_id,
                          name: p.name,
                          category: p.category,
                          price: p.price,
                        },
                      })
                      setOpen(true)
                    }}
                    className="rounded-lg px-3.5 py-1.5 text-sm font-semibold"
                    style={{ background: 'var(--ink)', color: 'var(--bg)' }}
                  >
                    Add
                  </button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      </div>
      <CartDrawer storeId={storeId} open={open} onClose={() => setOpen(false)} />
    </div>
  )
}
