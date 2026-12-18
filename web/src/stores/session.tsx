import { createContext, useContext, useEffect, useMemo, useReducer, useState } from 'react'
import type { ReactNode } from 'react'
import type { CartItem, Device } from '../api/types'
import { weekdayOf } from '../lib/format'

export interface Clock {
  mode: 'real' | 'travel'
  hour: number
  weekday: number
}
export interface SessionState {
  shopperId: string
  device: Device
  policy: string
  consent: 'full' | 'contextual'
  clock: Clock
  carts: Record<string, CartItem[]>
  saved: Record<string, CartItem[]>
  promo: Record<string, string | null>
}

export type Action =
  | { type: 'shopper'; id: string }
  | { type: 'device'; device: Device }
  | { type: 'policy'; policy: string }
  | { type: 'consent'; consent: 'full' | 'contextual' }
  | { type: 'clock'; clock: Partial<Clock> }
  | { type: 'add'; store: string; item: Omit<CartItem, 'qty'> }
  | { type: 'qty'; store: string; product_id: string; qty: number }
  | { type: 'clear'; store: string }
  | { type: 'restore'; store: string; item: CartItem }
  | { type: 'save'; store: string; product_id: string }
  | { type: 'unsave'; store: string; product_id: string }
  | { type: 'promo'; store: string; code: string | null }

const KEY = 'tme:session:v1'

export function defaultState(): SessionState {
  const narrow = typeof window !== 'undefined' && window.innerWidth < 768
  return {
    shopperId: 'shp_demo_ayush',
    device: narrow ? 'mobile' : 'desktop',
    policy: 'lin_ts',
    consent: 'full',
    clock: { mode: 'real', hour: 20, weekday: 4 },
    carts: {},
    saved: {},
    promo: {},
  }
}

export function reducer(s: SessionState, a: Action): SessionState {
  switch (a.type) {
    case 'shopper':
      return { ...s, shopperId: a.id }
    case 'device':
      return { ...s, device: a.device }
    case 'policy':
      return { ...s, policy: a.policy }
    case 'consent':
      return { ...s, consent: a.consent }
    case 'clock':
      return { ...s, clock: { ...s.clock, ...a.clock } }
    case 'add': {
      const cart = s.carts[a.store] ?? []
      const found = cart.find((c) => c.product_id === a.item.product_id)
      const next = found
        ? cart.map((c) => (c.product_id === a.item.product_id ? { ...c, qty: c.qty + 1 } : c))
        : [...cart, { ...a.item, qty: 1 }]
      return { ...s, carts: { ...s.carts, [a.store]: next } }
    }
    case 'qty': {
      const cart = (s.carts[a.store] ?? [])
        .map((c) => (c.product_id === a.product_id ? { ...c, qty: a.qty } : c))
        .filter((c) => c.qty > 0)
      return { ...s, carts: { ...s.carts, [a.store]: cart } }
    }
    case 'restore': {
      const cart = s.carts[a.store] ?? []
      const found = cart.find((c) => c.product_id === a.item.product_id)
      const next = found
        ? cart.map((c) =>
            c.product_id === a.item.product_id ? { ...c, qty: c.qty + a.item.qty } : c,
          )
        : [...cart, a.item]
      return { ...s, carts: { ...s.carts, [a.store]: next } }
    }
    case 'save': {
      const item = (s.carts[a.store] ?? []).find((c) => c.product_id === a.product_id)
      if (!item) return s
      const saved = [
        ...(s.saved?.[a.store] ?? []).filter((c) => c.product_id !== a.product_id),
        item,
      ]
      return {
        ...s,
        carts: {
          ...s.carts,
          [a.store]: (s.carts[a.store] ?? []).filter((c) => c.product_id !== a.product_id),
        },
        saved: { ...s.saved, [a.store]: saved },
      }
    }
    case 'unsave': {
      const item = (s.saved?.[a.store] ?? []).find((c) => c.product_id === a.product_id)
      if (!item) return s
      const cart = s.carts[a.store] ?? []
      return {
        ...s,
        carts: {
          ...s.carts,
          [a.store]: [...cart.filter((c) => c.product_id !== a.product_id), item],
        },
        saved: {
          ...s.saved,
          [a.store]: (s.saved[a.store] ?? []).filter((c) => c.product_id !== a.product_id),
        },
      }
    }
    case 'promo':
      return { ...s, promo: { ...(s.promo ?? {}), [a.store]: a.code } }
    case 'clear':
      return {
        ...s,
        carts: { ...s.carts, [a.store]: [] },
        promo: { ...(s.promo ?? {}), [a.store]: null },
      }
  }
}

function load(): SessionState {
  try {
    const raw = localStorage.getItem(KEY)
    if (raw) return { ...defaultState(), ...(JSON.parse(raw) as Partial<SessionState>) }
  } catch {
    /* ignore corrupt storage */
  }
  return defaultState()
}

interface Ctx {
  state: SessionState
  dispatch: (a: Action) => void
  /** Effective local hour/weekday: real clock unless time travel is on. */
  hour: number
  weekday: number
  travel: boolean
  now: Date
}

const SessionCtx = createContext<Ctx | null>(null)

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, undefined, load)
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    localStorage.setItem(KEY, JSON.stringify(state))
  }, [state])
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 15_000)
    return () => clearInterval(t)
  }, [])
  const value = useMemo<Ctx>(() => {
    const travel = state.clock.mode === 'travel'
    return {
      state,
      dispatch,
      travel,
      now,
      hour: travel ? state.clock.hour : now.getHours(),
      weekday: travel ? state.clock.weekday : weekdayOf(now),
    }
  }, [state, now])
  return <SessionCtx.Provider value={value}>{children}</SessionCtx.Provider>
}

export function useSession(): Ctx {
  const c = useContext(SessionCtx)
  if (!c) throw new Error('useSession outside SessionProvider')
  return c
}

export const cartTotal = (items: CartItem[]) => items.reduce((a, i) => a + i.price * i.qty, 0)
export const cartCount = (items: CartItem[]) => items.reduce((a, i) => a + i.qty, 0)
