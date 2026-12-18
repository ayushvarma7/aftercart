import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { api } from '../api/client'
import { CartDrawer } from '../components/CartDrawer'
import { ProductArt } from '../components/ProductArt'
import { money, titleCase } from '../lib/format'
import { StoreBar } from '../components/StoreBar'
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
      <StoreBar
        name={store.name}
        storeId={storeId}
        cart={{ count: cartCount(items), onOpen: () => setOpen(true) }}
      />
      <div
        className="py-10 sm:py-14"
        style={{
          background:
            'linear-gradient(rgba(0,0,0,.34), rgba(0,0,0,.34)), linear-gradient(120deg, var(--accent), var(--accent2))',
          color: '#fff',
        }}
      >
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <p className="text-sm font-semibold uppercase tracking-widest">
            {titleCase(store.vertical)}
          </p>
          <h1 className="mt-2 text-4xl font-extrabold tracking-tight sm:text-6xl">{store.name}</h1>
          <p className="mt-3 max-w-xl text-lg sm:text-xl">{store.tagline}</p>
        </div>
      </div>
      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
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
              className="group overflow-hidden rounded-2xl shadow-sm ring-1 ring-black/10 transition duration-200 hover:-translate-y-1 hover:shadow-xl"
              style={{ background: 'var(--surface)' }}
            >
              <div className="relative">
                <ProductArt id={p.product_id} category={p.category} className="h-44 object-cover" />
                <span
                  className="absolute left-3 top-3 rounded-full px-2.5 py-1 text-xs font-semibold"
                  style={{ background: 'var(--surface)', color: 'var(--ink)' }}
                >
                  {titleCase(p.category)}
                </span>
              </div>
              <div className="p-4">
                <h2 className="text-base font-semibold leading-snug">{p.name}</h2>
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
                    className="rounded-full px-4 py-2 text-sm font-semibold transition hover:opacity-85"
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
      <CartDrawer
        storeId={storeId}
        open={open}
        vertical={store.vertical}
        onClose={() => setOpen(false)}
      />
    </div>
  )
}
