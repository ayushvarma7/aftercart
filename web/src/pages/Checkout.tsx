import { useState } from 'react'
import type { FormEvent } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client'
import { buildDecideRequest, saveOrder } from '../lib/order'
import { money } from '../lib/format'
import { StoreBar } from '../components/StoreBar'
import { storeStyle } from '../lib/theme'
import { cartTotal, useSession } from '../stores/session'
import { useStore } from './Store'

const STEPS = [
  'Contacting your bank (pretend)…',
  'Confirming payment (pretend)…',
  'Choosing your one offer…',
]

const field =
  'mt-1 w-full rounded-lg border px-3 py-2 outline-none focus:ring-2 focus:ring-[var(--accent)]'

export function Checkout() {
  const { storeId = '' } = useParams()
  const store = useStore(storeId)
  const { state, dispatch, hour, weekday, travel } = useSession()
  const nav = useNavigate()
  const qc = useQueryClient()
  const items = state.carts[storeId] ?? []
  const total = cartTotal(items)
  const [step, setStep] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  if (items.length === 0 && step === null) return <Navigate to={`/s/${storeId}`} replace />

  async function pay(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setStep(0)
    const req = buildDecideRequest({
      shopperId: state.shopperId,
      storeId,
      items,
      device: state.device,
      hour,
      weekday,
      travel,
      policy: state.policy,
    })
    const timers = [setTimeout(() => setStep(1), 600), setTimeout(() => setStep(2), 1200)]
    try {
      const [res] = await Promise.all([api.decide(req), new Promise((r) => setTimeout(r, 1700))])
      saveOrder(res.order_id, {
        storeId,
        items,
        total,
        rounds: [{ id: res.decision_id, label: 'Your order', req, res }],
      })
      dispatch({ type: 'clear', store: storeId })
      void qc.invalidateQueries({ queryKey: ['shoppers'] })
      nav(`/s/${storeId}/confirmation/${res.order_id}`)
    } catch (err) {
      setStep(null)
      setError(err instanceof Error ? err.message : 'Something went wrong')
    } finally {
      timers.forEach(clearTimeout)
    }
  }

  return (
    <div style={storeStyle(store)} className="min-h-screen">
      <StoreBar name={store?.name ?? ''} storeId={storeId} step="Secure checkout (demo)" />
      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        <Link to={`/s/${storeId}`} className="text-sm opacity-90 hover:opacity-100">
          ← Back to {store?.name ?? 'store'}
        </Link>
        <h1 className="mb-6 mt-2 text-3xl font-extrabold">Checkout</h1>
        <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
          <form
            onSubmit={pay}
            className="space-y-4 rounded-2xl p-5 shadow-sm ring-1 ring-black/10"
            style={{ background: 'var(--surface)' }}
          >
            <div
              role="note"
              className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900"
            >
              <strong>DEMO ONLY.</strong> These fields hold fake values. Nothing is charged and
              nothing here is stored. Please do not type real payment or personal details.
            </div>
            <label className="block text-sm font-medium">
              Name (demo)
              <input
                className={field}
                defaultValue="Demo Shopper"
                autoComplete="off"
                name="demo_name"
                style={{
                  borderColor: 'color-mix(in srgb, var(--ink) 25%, transparent)',
                  background: 'var(--bg)',
                }}
              />
            </label>
            <label className="block text-sm font-medium">
              Delivery address (demo)
              <input
                className={field}
                defaultValue="1 Example Street, Faketown"
                autoComplete="off"
                name="demo_address"
                style={{
                  borderColor: 'color-mix(in srgb, var(--ink) 25%, transparent)',
                  background: 'var(--bg)',
                }}
              />
            </label>
            <div className="grid grid-cols-[1fr_90px_90px] gap-3">
              <label className="block text-sm font-medium">
                Card number (demo)
                <input
                  className={`${field} tnum`}
                  defaultValue="4242 4242 4242 4242"
                  autoComplete="off"
                  inputMode="numeric"
                  name="demo_card"
                  style={{
                    borderColor: 'color-mix(in srgb, var(--ink) 25%, transparent)',
                    background: 'var(--bg)',
                  }}
                />
              </label>
              <label className="block text-sm font-medium">
                Expiry
                <input
                  className={`${field} tnum`}
                  defaultValue="12 / 34"
                  autoComplete="off"
                  name="demo_exp"
                  style={{
                    borderColor: 'color-mix(in srgb, var(--ink) 25%, transparent)',
                    background: 'var(--bg)',
                  }}
                />
              </label>
              <label className="block text-sm font-medium">
                CVC
                <input
                  className={`${field} tnum`}
                  defaultValue="123"
                  autoComplete="off"
                  name="demo_cvc"
                  style={{
                    borderColor: 'color-mix(in srgb, var(--ink) 25%, transparent)',
                    background: 'var(--bg)',
                  }}
                />
              </label>
            </div>
            {error && (
              <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
                {error}
              </p>
            )}
            <button
              type="submit"
              data-testid="pay"
              disabled={step !== null}
              className="w-full rounded-xl py-3.5 text-lg font-bold shadow-lg disabled:opacity-60"
              style={{
                background:
                  'linear-gradient(rgba(0,0,0,.3), rgba(0,0,0,.3)), linear-gradient(var(--accent), var(--accent))',
                color: '#fff',
              }}
            >
              Pay {money(total)}
            </button>
          </form>
          <aside
            className="h-fit rounded-2xl p-5 shadow-sm ring-1 ring-black/10"
            style={{ background: 'var(--surface)' }}
            aria-label="Order summary"
          >
            <h2 className="mb-3 font-semibold">Order summary</h2>
            <ul className="divide-y divide-current/10">
              {items.map((i) => (
                <li key={i.product_id} className="flex justify-between py-2 text-sm">
                  <span>
                    {i.qty} × {i.name}
                  </span>
                  <span className="tnum">{money(i.price * i.qty)}</span>
                </li>
              ))}
            </ul>
            <div className="mt-3 flex justify-between border-t border-current/10 pt-3 text-lg font-bold">
              <span>Total</span>
              <span className="tnum">{money(total)}</span>
            </div>
          </aside>
        </div>
      </div>
      {step !== null && (
        <div
          role="status"
          aria-live="polite"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-6 backdrop-blur-sm"
        >
          <div className="w-full max-w-sm rounded-2xl bg-white p-8 text-center text-slate-900 shadow-2xl">
            <div
              className="moment-ring mx-auto mb-5 h-14 w-14 rounded-full border-4 border-slate-200 border-t-amber-400"
              style={{ animation: 'spin 0.9s linear infinite' }}
            />
            <p className="font-semibold">Processing…</p>
            <p className="mt-1 text-sm text-slate-600">{STEPS[step]}</p>
          </div>
          <style>{'@keyframes spin{to{transform:rotate(360deg)}}'}</style>
        </div>
      )}
    </div>
  )
}
