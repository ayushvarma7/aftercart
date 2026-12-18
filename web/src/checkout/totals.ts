import type { CartItem } from '../api/types'
import { FREE_SHIPPING_THRESHOLD, PROMOS, TAX_RATE, deliveryFor } from '../config/commerce'
import type { DeliveryOption, Promo } from '../config/commerce'

export const subtotalOf = (items: CartItem[]) => items.reduce((a, i) => a + i.price * i.qty, 0)

export function findPromo(code: string): Promo | undefined {
  return PROMOS.find((p) => p.code === code.trim().toUpperCase())
}

export function promoError(code: string, subtotal: number): string | null {
  const p = findPromo(code)
  if (!p) return 'That code is not valid. Try WELCOME10, SAVE5 or FREESHIP.'
  if (p.minSubtotal && subtotal < p.minSubtotal)
    return `This code needs at least $${p.minSubtotal} in your cart.`
  return null
}

export interface Totals {
  subtotal: number
  promoDiscount: number
  perkDiscount: number
  shipping: number
  tax: number
  total: number
  freeShippingLeft: number
  promo?: Promo
}

export function computeTotals(p: {
  items: CartItem[]
  vertical?: string
  promoCode?: string | null
  deliveryId?: string | null
  perkDiscount?: number
}): Totals {
  const subtotal = subtotalOf(p.items)
  const promo =
    p.promoCode && !promoError(p.promoCode, subtotal) ? findPromo(p.promoCode) : undefined
  const promoDiscount = promo
    ? Math.min(
        subtotal,
        (promo.percent ? (subtotal * promo.percent) / 100 : 0) + (promo.amount ?? 0),
      )
    : 0
  const perkDiscount = Math.min(p.perkDiscount ?? 0, subtotal - promoDiscount)
  const opts = deliveryFor(p.vertical)
  const d: DeliveryOption = opts.find((o) => o.id === p.deliveryId) ?? opts[0]!
  const free =
    (d.freeOverThreshold && subtotal >= FREE_SHIPPING_THRESHOLD) ||
    (promo?.freeShipping && d.freeOverThreshold !== undefined)
  const shipping = p.items.length === 0 ? 0 : free ? 0 : d.price
  const taxable = subtotal - promoDiscount - perkDiscount
  const tax = Math.round(taxable * TAX_RATE * 100) / 100
  const total = Math.round((taxable + shipping + tax) * 100) / 100
  return {
    subtotal,
    promoDiscount,
    perkDiscount,
    shipping,
    tax,
    total,
    freeShippingLeft: Math.max(0, FREE_SHIPPING_THRESHOLD - subtotal),
    promo,
  }
}
