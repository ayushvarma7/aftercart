import type {
  Placement,
  CartItem,
  DecideRequest,
  DecideResponse,
  Device,
  Diff,
  Outcome,
} from '../api/types'

export interface Round {
  id: string
  label: string
  req: DecideRequest
  res: DecideResponse
  outcome?: Outcome
  diff?: Diff
}
export interface OrderSnapshot {
  storeId: string
  items: CartItem[]
  total: number
  rounds: Round[]
  sessionId?: string
  discount?: number
  checkout?: CheckoutSnapshot
}

/** What the confirmation, receipt and tracking pages need to know about the checkout. */
export interface CheckoutSnapshot {
  email: string
  name: string
  address: string
  vertical: string
  deliveryLabel: string
  deliveryDetail: string
  /** ISO date the order arrives (or the event and trip date for digital goods) */
  arrives: string
  subtotal: number
  promoCode?: string
  promoDiscount: number
  shipping: number
  tax: number
  /** ticketing: seats, travel: traveler, food: note */
  extra?: string
  eventDate?: string
  trip?: { depart: string; back: string }
  cardLast4: string
  guest: boolean
}

/** One checkout session per store: cart, payment, confirmation and order status share it. */
const sidKey = (store: string) => `tme:sid:${store}`
export function getSessionId(store: string): string {
  let sid = sessionStorage.getItem(sidKey(store))
  if (!sid) {
    sid = `ses_${Math.random().toString(36).slice(2, 12)}`
    sessionStorage.setItem(sidKey(store), sid)
  }
  return sid
}
export function endSession(store: string): void {
  sessionStorage.removeItem(sidKey(store))
}

export function buildDecideRequest(p: {
  shopperId: string
  storeId: string
  items: CartItem[]
  device: Device
  hour: number
  weekday: number
  travel: boolean
  policy: string
  placement?: Placement
  consent?: 'full' | 'contextual'
  sessionId?: string
}): DecideRequest {
  return {
    shopper_id: p.shopperId,
    retailer_id: p.storeId,
    items: p.items.map((i) => ({
      product_id: i.product_id,
      category: i.category,
      price: i.price,
      qty: i.qty,
    })),
    device: p.device,
    client_time: { local_hour: p.hour, weekday: p.weekday, time_travel: p.travel },
    policy: p.policy,
    placement: p.placement ?? 'confirmation',
    session_id: p.sessionId ?? null,
    consent: p.consent ?? 'full',
  }
}

const key = (orderId: string) => `tme:order:${orderId}`

export function saveOrder(orderId: string, snap: OrderSnapshot): void {
  sessionStorage.setItem(key(orderId), JSON.stringify(snap))
}
export function loadOrder(orderId: string): OrderSnapshot | null {
  try {
    const raw = sessionStorage.getItem(key(orderId))
    return raw ? (JSON.parse(raw) as OrderSnapshot) : null
  } catch {
    return null
  }
}
