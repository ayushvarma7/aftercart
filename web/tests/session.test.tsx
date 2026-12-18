import { reducer, defaultState, cartTotal, cartCount } from '../src/stores/session'
import { bucketOf, hourLabel, pct, money, weekdayOf } from '../src/lib/format'
import { buildDecideRequest } from '../src/lib/order'
import { onColor } from '../src/lib/theme'

const item = { product_id: 'p1', name: 'Thing', category: 'concert', price: 10 }

describe('cart reducer', () => {
  it('adds, increments, changes qty and clears', () => {
    let s = defaultState()
    s = reducer(s, { type: 'add', store: 'a', item })
    s = reducer(s, { type: 'add', store: 'a', item })
    expect(s.carts.a).toEqual([{ ...item, qty: 2 }])
    expect(cartTotal(s.carts.a ?? [])).toBe(20)
    s = reducer(s, { type: 'qty', store: 'a', product_id: 'p1', qty: 5 })
    expect(cartCount(s.carts.a ?? [])).toBe(5)
    s = reducer(s, { type: 'qty', store: 'a', product_id: 'p1', qty: 0 })
    expect(s.carts.a).toEqual([])
    s = reducer(reducer(s, { type: 'add', store: 'a', item }), { type: 'clear', store: 'a' })
    expect(s.carts.a).toEqual([])
  })
  it('keeps carts per store and updates controls', () => {
    let s = reducer(defaultState(), { type: 'add', store: 'a', item })
    s = reducer(s, { type: 'device', device: 'tablet' })
    s = reducer(s, { type: 'clock', clock: { mode: 'travel', hour: 9 } })
    s = reducer(s, { type: 'policy', policy: 'random' })
    expect(s.carts.b).toBeUndefined()
    expect([s.device, s.clock.hour, s.clock.mode, s.policy]).toEqual([
      'tablet',
      9,
      'travel',
      'random',
    ])
  })
})

describe('helpers', () => {
  it('formats', () => {
    expect(money(12)).toBe('$12.00')
    expect(pct(0.1234)).toBe('12.3%')
    expect(pct(null)).toBe('n/a')
    expect(hourLabel(7)).toBe('07:00')
    expect(bucketOf(20)).toBe('evening')
    expect(bucketOf(2)).toBe('night')
    expect(weekdayOf(new Date('2026-12-14T12:00:00'))).toBe(0) // Monday
  })
  it('builds a decide request from the cart and clock', () => {
    const req = buildDecideRequest({
      shopperId: 's',
      storeId: 'stagepass',
      items: [{ ...item, qty: 2 }],
      device: 'mobile',
      hour: 20,
      weekday: 4,
      travel: true,
      policy: 'lin_ts',
    })
    expect(req.items[0]).toEqual({ product_id: 'p1', category: 'concert', price: 10, qty: 2 })
    expect(req.client_time).toEqual({ local_hour: 20, weekday: 4, time_travel: true })
  })
  it('picks readable text colours', () => {
    expect(onColor('#ffffff')).toBe('#111827')
    expect(onColor('#0f0b1e')).toBe('#ffffff')
  })
})
