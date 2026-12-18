import type { CartItem, DecideRequest, DecideResponse, Device, Diff, Outcome } from '../api/types'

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
