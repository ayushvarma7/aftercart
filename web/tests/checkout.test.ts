import { describe, expect, it } from 'vitest'
import { computeTotals, promoError } from '../src/checkout/totals'
import { formatCard, formatExpiry, validateCard, cardKind, luhn } from '../src/checkout/card'

const items = [{ product_id: 'a', name: 'A', category: 'c', price: 40, retailer_id: 'r', qty: 2 }]

describe('totals', () => {
  it('adds shipping and tax, and promo lowers both', () => {
    const t = computeTotals({ items, vertical: 'apparel' })
    expect(t.subtotal).toBe(80)
    expect(t.shipping).toBe(5.99)
    expect(t.tax).toBe(6.4)
    const p = computeTotals({ items, vertical: 'apparel', promoCode: 'welcome10' })
    expect(p.promoDiscount).toBe(8)
    expect(p.total).toBeLessThan(t.total)
  })
  it('free shipping over the threshold and with FREESHIP', () => {
    const big = [{ ...items[0]!, qty: 3 }]
    expect(computeTotals({ items: big, vertical: 'apparel' }).shipping).toBe(0)
    expect(computeTotals({ items, vertical: 'apparel', promoCode: 'FREESHIP' }).shipping).toBe(0)
  })
  it('rejects unknown codes and unmet minimums', () => {
    expect(promoError('NOPE', 50)).toMatch(/not valid/)
    expect(promoError('SAVE5', 10)).toMatch(/at least/)
    expect(promoError('SAVE5', 50)).toBeNull()
  })
  it('perk discount never exceeds the subtotal', () => {
    expect(computeTotals({ items, perkDiscount: 1000 }).perkDiscount).toBe(80)
  })
})

describe('card', () => {
  it('formats and detects shape', () => {
    expect(formatCard('4242424242424242')).toBe('4242 4242 4242 4242')
    expect(cardKind('378282246310005')).toBe('fifteen')
    expect(formatExpiry('1234')).toBe('12 / 34')
    expect(luhn('4242424242424242')).toBe(true)
  })
  it('validates expiry, cvc and number', () => {
    const ok = { number: '4242 4242 4242 4242', expiry: '12 / 34', cvc: '123', name: 'A' }
    expect(validateCard(ok, new Date('2026-01-01'))).toEqual({})
    expect(validateCard({ ...ok, expiry: '01 / 20' }, new Date('2026-01-01')).expiry).toMatch(
      /expired/,
    )
    expect(validateCard({ ...ok, number: '1234' }).number).toBeDefined()
    expect(validateCard({ ...ok, cvc: '1' }).cvc).toBeDefined()
  })
})
